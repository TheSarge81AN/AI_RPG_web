"""Risoluzione deterministica delle mosse Ironsworn (Datasworn \"classic\")."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional

from IRONSWORN import ironsworn_dadi as dadi
from IRONSWORN import ironsworn_dati as dati
from IRONSWORN import ironsworn_personaggio as pgmod
from IRONSWORN import ironsworn_tracce as tracce

SLANCIO = "momentum"

EFFETTI_AUTOMATICI: dict[str, dict[str, list[tuple[str, int]]]] = {
    "adventure/face_danger": {dadi.COLPO_FORTE: [(SLANCIO, 1)]},
    "adventure/secure_an_advantage": {dadi.COLPO_DEBOLE: [(SLANCIO, 1)]},
    "adventure/gather_information": {dadi.COLPO_FORTE: [(SLANCIO, 2)], dadi.COLPO_DEBOLE: [(SLANCIO, 1)]},
    "adventure/resupply": {dadi.COLPO_FORTE: [("supply", 2)]},
    "quest/swear_an_iron_vow": {dadi.COLPO_FORTE: [(SLANCIO, 2)], dadi.COLPO_DEBOLE: [(SLANCIO, 1)]},
    "suffer/endure_harm": {dadi.FALLIMENTO: [(SLANCIO, -1)]},
    "suffer/endure_stress": {dadi.FALLIMENTO: [(SLANCIO, -1)]},
}
XP_VOTO = {
    "troublesome": (1, 0), "dangerous": (2, 1), "formidable": (3, 2), "extreme": (4, 3), "epic": (5, 4),
}


@dataclass
class RisultatoMossa:
    mossa: str
    nome: str
    esito: Optional[dict] = None
    testo: str = ""
    effetti: list[str] = field(default_factory=list)
    bruciabile: bool = False
    note: list[str] = field(default_factory=list)

    def per_registrazione(self) -> dict:
        return {"mossa": self.mossa, "nome": self.nome, "esito": self.esito, "effetti": self.effetti}


def _valore_opzione(pg: dict, opzione: dict) -> tuple[int, str]:
    if opzione["using"] == "stat":
        return pg["statistiche"][opzione["stat"]], opzione["stat"]
    if opzione["using"] == "condition_meter":
        return pg["indicatori"][opzione["condition_meter"]], opzione["condition_meter"]
    raise ValueError(f"Opzione di tiro non supportata: {opzione['using']}")


def _scegli_opzione(pg: dict, mossa: dict, scelta: Optional[str]) -> tuple[int, str]:
    candidate = [o for o in dati.opzioni_tiro(mossa) if o["using"] in ("stat", "condition_meter")]
    if not candidate:
        raise ValueError("Questa mossa non prevede un tiro azione.")
    if scelta:
        scelta = scelta.lower()
        for o in candidate:
            valore, nome = _valore_opzione(pg, o)
            if nome == scelta:
                return valore, nome
        raise ValueError(f"Per questa mossa usa: {', '.join(_valore_opzione(pg, o)[1] for o in candidate)}")
    return max((_valore_opzione(pg, o) for o in candidate), key=lambda x: x[0])


def _applica_effetto(pg: dict, bersaglio: str, delta: int) -> str:
    if bersaglio == SLANCIO:
        valore = pgmod.cambia_slancio(pg, delta)
        return f"Slancio {delta:+d} → {valore}"
    valore = pgmod.cambia_indicatore(pg, bersaglio, delta)
    return f"{pgmod.NOMI_INDICATORI[bersaglio]} {delta:+d} → {valore}"


def risolvi_azione(
    pg: dict, chiave_mossa: str, scelta: Optional[str] = None, bonus: int = 0,
    brucia: bool = False, rng: Optional[random.Random] = None,
) -> RisultatoMossa:
    """Tira una mossa con tiro azione e applica gli effetti automatici."""
    chiave, mossa = dati.trova_mossa(chiave_mossa)
    if mossa["roll_type"] != "action_roll":
        raise ValueError(f"{mossa['name']} non è una mossa con tiro azione.")
    valore, usato = _scegli_opzione(pg, mossa, scelta)
    esito = dadi.tiro_azione(valore, bonus, pg["slancio"], rng)
    risultato = RisultatoMossa(chiave, mossa["name"])
    risultato.note.append(f"+{usato} ({valore})" + (f" {bonus:+d}" if bonus else ""))
    if brucia and esito.bruciabile:
        esito = esito.brucia(pg["slancio"])
        risultato.effetti.append(f"Slancio bruciato ({pgmod.brucia_slancio(pg)} → {pg['slancio']})")
    risultato.bruciabile = esito.bruciabile
    risultato.esito = esito.per_registrazione()
    risultato.testo = dati.pulisci_testo(
        (mossa.get("outcomes") or {}).get(dadi.CHIAVE_DATASWORN[esito.esito], {}).get("text", "")
    )
    for bersaglio, delta in EFFETTI_AUTOMATICI.get(chiave, {}).get(esito.esito, []):
        risultato.effetti.append(_applica_effetto(pg, bersaglio, delta))

    if not pg.get("morto") and pg["indicatori"]["health"] == 0:
        morte = muori(pg)
        risultato.effetti.extend(morte.effetti)
        risultato.testo = morte.testo

    return risultato


def applica_bruciatura(pg: dict, registrazione: dict) -> RisultatoMossa:
    """Applica la bruciatura dello slancio a un tiro azione già effettuato, senza nuovo dado."""
    esito_registrato = registrazione.get("esito") or {}
    if not esito_registrato.get("bruciabile", False):
        raise ValueError("Non c'è un tiro bruciabile in sospeso per questo personaggio.")

    slancio = pg["slancio"]
    nuovo = dadi.tiro_azione_da_valori(
        esito_registrato["punteggio"],
        esito_registrato["sfida"],
        slancio,
    )
    pgmod.brucia_slancio(pg)

    risultato = RisultatoMossa(registrazione["mossa"], registrazione["nome"])
    risultato.esito = nuovo.per_registrazione()
    risultato.effetti.append(f"Slancio bruciato → {pg['slancio']}")
    risultato.testo = dati.pulisci_testo(
        (dati.trova_mossa(registrazione["mossa"])[1].get("outcomes") or {})
        .get(dadi.CHIAVE_DATASWORN[nuovo.esito], {})
        .get("text", "")
    )
    return risultato


def risolvi_progresso(
    pg: dict, traccia: dict, chiave_mossa: str, rng: Optional[random.Random] = None,
) -> RisultatoMossa:
    """Tiro progresso (fulfill_your_vow, reach_your_destination, end_the_fight, ...)."""
    chiave, mossa = dati.trova_mossa(chiave_mossa)
    if mossa["roll_type"] != "progress_roll":
        raise ValueError(f"{mossa['name']} non è una mossa di progresso.")
    esito = dadi.tiro_progresso(traccia["tacche"], rng)
    risultato = RisultatoMossa(chiave, mossa["name"], esito.per_registrazione())
    risultato.testo = dati.pulisci_testo(
        (mossa.get("outcomes") or {}).get(dadi.CHIAVE_DATASWORN[esito.esito], {}).get("text", "")
    )
    risultato.note.append(f"Progresso {tracce.caselle_piene(traccia)}/10 su {traccia['nome']}")
    if esito.esito != dadi.FALLIMENTO:
        traccia["completata"] = True
        risultato.effetti.append(f"Traccia «{traccia['nome']}» completata")
        if chiave == "quest/fulfill_your_vow":
            xp = XP_VOTO[traccia["rango"]][0 if esito.esito == dadi.COLPO_FORTE else 1]
            pgmod.guadagna_xp(pg, xp)
            risultato.effetti.append(f"XP +{xp}")
    return risultato


def elenca_mosse_testo() -> str:
    righe = []
    for chiave, mossa in dati.elenca_mosse().items():
        righe.append(f"{chiave} — {mossa['name']} ({mossa['roll_type']})")
    return "\n".join(righe)

def muori(pg: dict) -> RisultatoMossa:
    """Segna il personaggio come morto e lo manda nel cimitero."""
    if pg.get("morto"):
        raise ValueError(f"{pg['nome']} è già nel cimitero.")

    pg["morto"] = True
    for indicatore in ("health", "spirit", "supply"):
        pg["indicatori"][indicatore] = 0

    risultato = RisultatoMossa("character/death", "Morte")
    risultato.effetti.append(f"{pg['nome']} è morto e ora è nel cimitero.")
    risultato.testo = (
        "La storia di questo personaggio si conclude qui. "
        "Il suo nome resta nel cimitero degli eroi."
    )
    return risultato