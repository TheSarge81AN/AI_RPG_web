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
AFFRONTARE_PERICOLO = "adventure/face_danger"
ESITI_PERICOLO = {
    dadi.COLPO_FORTE: "Riesci. Ottieni +1 Slancio.",
    dadi.COLPO_DEBOLE: "Riesci, ma devi scegliere un costo.",
    dadi.FALLIMENTO: "Fallisci o un imprevisto compromette il tuo progresso. Paga il prezzo.",
}

EFFETTI_AUTOMATICI: dict[str, dict[str, list[tuple[str, int]]]] = {
    AFFRONTARE_PERICOLO: {dadi.COLPO_FORTE: [(SLANCIO, 1)]},
    "adventure/secure_an_advantage": {dadi.COLPO_DEBOLE: [(SLANCIO, 1)]},
    "adventure/gather_information": {dadi.COLPO_FORTE: [(SLANCIO, 2)], dadi.COLPO_DEBOLE: [(SLANCIO, 1)]},
    "adventure/resupply": {dadi.COLPO_FORTE: [("supply", 2)]},
    "quest/swear_an_iron_vow": {dadi.COLPO_FORTE: [(SLANCIO, 2)], dadi.COLPO_DEBOLE: [(SLANCIO, 1)]},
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
    if esito.slancio_bruciato:
        risultato.effetti.append(f"Slancio bruciato ({pgmod.brucia_slancio(pg)} → {pg['slancio']})")
    elif esito.esito != dadi.COLPO_FORTE and not dadi.tiro_azione_da_valori(
        esito.punteggio, esito.sfida, pg["slancio"],
    ).bruciabile:
        risultato.effetti.append(
            f"Slancio {pg['slancio']} non migliora questo tiro. Il valore deve superare il punteggio "
            "e battere almeno un dado sfida in più. La parità non batte il dado."
        )
    risultato.bruciabile = esito.bruciabile
    risultato.esito = esito.per_registrazione()
    risultato.testo = dati.pulisci_testo(
        (mossa.get("outcomes") or {}).get(dadi.CHIAVE_DATASWORN[esito.esito], {}).get("text", "")
    )
    if chiave == AFFRONTARE_PERICOLO:
        risultato.nome = "Affrontare il pericolo (Face Danger)"
        risultato.testo = ESITI_PERICOLO[esito.esito]
    
    for bersaglio, delta in EFFETTI_AUTOMATICI.get(chiave, {}).get(esito.esito, []):
        risultato.effetti.append(_applica_effetto(pg, bersaglio, delta))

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

TABELLA_CONSEGUENZE = [
    (10, "mortale", "Il danno è mortale: Face Death."),
    (20, "morente", "Stai morendo: cura con Heal entro un'ora o due, o Face Death."),
    (35, "privo_sensi", "Sei privo di sensi. Se sei alla mercé di un nemico spietato, Face Death."),
    (50, "stordito", "Sei stordito: se compi uno sforzo prima di una pausa, tira di nuovo sulla tabella."),
    (100, "in_piedi", "Sei malconcio ma ancora in piedi."),
]
DEBILITA_DANNO = ("ferito", "mutilato")


def tira_conseguenza(rng: Optional[random.Random] = None) -> tuple[int, str, str]:
    tiro = (rng or random).randint(1, 100)
    for massimo, codice, testo in TABELLA_CONSEGUENZE:
        if tiro <= massimo:
            return tiro, codice, testo
    raise ValueError("Tiro fuori tabella.")


def risolvi_endure_harm(
    pg: dict, danno: int, scelta_forte: str = "slancio", su_zero: str = "ferito",
    rng: Optional[random.Random] = None,
) -> RisultatoMossa:
    """Endure Harm. scelta_forte: 'slancio' | 'salute'. su_zero: 'ferito' | 'mutilato' | 'tabella'."""
    if pg.get("morto"):
        raise ValueError(f"{pg['nome']} è già nel cimitero.")
    if danno < 1:
        raise ValueError("Il danno deve essere almeno 1.")
    if scelta_forte not in ("slancio", "salute"):
        raise ValueError("scelta_forte: slancio o salute.")
    if su_zero not in (*DEBILITA_DANNO, "tabella"):
        raise ValueError("su_zero: ferito, mutilato o tabella.")

    chiave, mossa = dati.trova_mossa("endure_harm")
    risultato = RisultatoMossa(chiave, mossa["name"])
    ind = pg["indicatori"]

    perso = min(danno, ind["health"])
    residuo = danno - perso
    if perso:
        risultato.effetti.append(_applica_effetto(pg, "health", -perso))
    if residuo:
        risultato.effetti.append(_applica_effetto(pg, SLANCIO, -residuo))

    forza, salute = pg["statistiche"]["iron"], ind["health"]
    usato, valore = ("iron", forza) if forza >= salute else ("health", salute)
    esito = dadi.tiro_azione(valore, 0, pg["slancio"], rng)
    if esito.slancio_bruciato:
        risultato.effetti.append(f"Slancio bruciato ({pgmod.brucia_slancio(pg)} → {pg['slancio']})")
    risultato.esito = esito.per_registrazione()
    risultato.note.append(f"+{usato} ({valore})")
    risultato.testo = dati.pulisci_testo(
        (mossa.get("outcomes") or {}).get(dadi.CHIAVE_DATASWORN[esito.esito], {}).get("text", "")
    )

    if esito.esito == dadi.COLPO_FORTE:
        if scelta_forte == "salute" and ind["health"] > 0:
            risultato.effetti.append(_applica_effetto(pg, SLANCIO, -1))
            risultato.effetti.append(_applica_effetto(pg, "health", +1))
        else:
            risultato.effetti.append(_applica_effetto(pg, SLANCIO, +1))
    elif esito.esito == dadi.FALLIMENTO:
        risultato.effetti.append(_applica_effetto(pg, SLANCIO, -1))
        if ind["health"] == 0:
            _conseguenza_a_zero(pg, risultato, su_zero, rng)
    return risultato


def risolvi_resistenza_stress(pg: dict, stress: int, rng) -> RisultatoMossa:
    perso = min(stress, pg["indicatori"]["spirit"])
    costo = [_applica_effetto(pg, "spirit", -perso)]
    if stress > perso:
        costo.append(_applica_effetto(pg, SLANCIO, -(stress - perso)))
    risultato = risolvi_azione(pg, "endure_stress", rng=rng)
    risultato.nome = "Resistere allo stress"
    esito = risultato.esito["esito"]
    risultato.testo = "Resisti allo stress e prosegui."
    if esito == dadi.COLPO_FORTE:
        risultato.effetti.append(_applica_effetto(pg, SLANCIO, 1))
    if esito == dadi.FALLIMENTO:
        risultato.testo = "Lo stress ti costa ulteriore Slancio."
    if esito == dadi.FALLIMENTO and pg["indicatori"]["spirit"] == 0:
        for impatto, nome in (("shaken", "Scosso"), ("corrupted", "Corrotto")):
            if not pg["impatti"][impatto]:
                pgmod.imposta_impatto(pg, impatto)
                risultato.effetti.append(f"Impatto segnato: {nome}.")
                break
        else:
            risultato.testo = "Tira sulla tabella Resistere allo stress con /oracolo moves/endure_stress."
    risultato.effetti[:0] = costo
    return risultato


IMPATTO_DANNO = {"ferito": "wounded", "mutilato": "maimed"}

def _conseguenza_a_zero(pg: dict, risultato: RisultatoMossa, scelta: str, rng) -> None:
    libere = [nome for nome, impatto in IMPATTO_DANNO.items() if not pg["impatti"][impatto]]
    if scelta != "tabella" and libere:
        scelta_effettiva = scelta if scelta in libere else libere[0]
        if scelta_effettiva != scelta:
            risultato.note.append(f"{scelta} era già segnato: segnato {scelta_effettiva}.")
        pgmod.imposta_impatto(pg, IMPATTO_DANNO[scelta_effettiva], True)
        risultato.effetti.append(f"Impatto segnato: {IMPATTO_DANNO[scelta_effettiva]}")
        return
    tiro, codice, testo = tira_conseguenza(rng)
    risultato.effetti.append(f"Tabella conseguenze (d100 = {tiro}): {testo}")
    if codice == "mortale":
        risultato.note.append("Face Death richiesto (usa /morte se il fallimento è confermato).")
    elif codice == "morente":
        risultato.note.append("Heal entro un'ora o due, o Face Death.")
    elif codice == "privo_sensi":
        risultato.note.append("Sei privo di sensi: se sei alla mercé di un nemico spietato, Face Death.")
    elif codice == "stordito":
        risultato.note.append("Sei stordito: se compi uno sforzo prima di una pausa, tira di nuovo sulla tabella.")
