"""Risoluzione deterministica delle mosse Ironsworn (Datasworn \"classic\")."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional

from IRONSWORN import ironsworn_dadi as dadi
from IRONSWORN import ironsworn_dati as dati
from IRONSWORN import ironsworn_personaggio as pgmod
from IRONSWORN import ironsworn_oracoli as oracoli
from IRONSWORN import ironsworn_tracce as tracce
from IRONSWORN.ironsworn_mosse_it import ESITI_MOSSE

SLANCIO = "momentum"
AFFRONTARE_PERICOLO = "adventure/face_danger"
SOPPORTA_DANNO = "suffer/endure_harm"
SOPPORTA_STRESS = "suffer/endure_stress"
MOSSE_ATTACCO_FELINO = ("combat/enter_the_fray", "combat/strike")
MOSSE_ATTACCO_CON_ARCO = ("combat/strike", "combat/clash")
_ESITI = (dadi.COLPO_FORTE, dadi.COLPO_DEBOLE, dadi.FALLIMENTO)
_TIPI_TIRO = {"action_roll": "tiro d’azione", "progress_roll": "tiro di progresso", "no_roll": "senza tiro",
              "special_roll": "tiro speciale"}

EFFETTI_AUTOMATICI: dict[str, dict[str, list[tuple[str, int]]]] = {
    AFFRONTARE_PERICOLO: {dadi.COLPO_FORTE: [(SLANCIO, 1)]},
    "adventure/secure_an_advantage": {dadi.COLPO_DEBOLE: [(SLANCIO, 1)]},
    "adventure/gather_information": {dadi.COLPO_FORTE: [(SLANCIO, 2)], dadi.COLPO_DEBOLE: [(SLANCIO, 1)]},
    "adventure/resupply": {dadi.COLPO_FORTE: [("supply", 2)]},
    "relationship/compel": {dadi.COLPO_FORTE: [(SLANCIO, 1)], dadi.COLPO_DEBOLE: [(SLANCIO, 1)]},
    "relationship/draw_the_circle": {dadi.COLPO_FORTE: [(SLANCIO, 1)]},
    "combat/enter_the_fray": {dadi.COLPO_FORTE: [(SLANCIO, 2)]},
    "combat/battle": {dadi.COLPO_FORTE: [(SLANCIO, 2)]},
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
        raise ValueError("Questa mossa non prevede un tiro di azione.")
    if scelta:
        scelta = scelta.lower()
        for o in candidate:
            valore, nome = _valore_opzione(pg, o)
            if nome == scelta:
                return valore, nome
        raise ValueError(f"Per questa mossa usa: {', '.join(_valore_opzione(pg, o)[1] for o in candidate)}")
    return max((_valore_opzione(pg, o) for o in candidate), key=lambda x: x[0])


def applica_effetto(pg: dict, bersaglio: str, delta: int) -> str:
    if bersaglio == SLANCIO:
        prima = pg["slancio"]
        valore = pgmod.cambia_slancio(pg, delta)
        residuo = dadi.SLANCIO_MIN - (prima + delta)
        if residuo > 0:
            pg["costo_battuta_arresto"] = pg.get("costo_battuta_arresto", 0) + residuo
            return f"Slancio {valore - prima:+d} → {valore}. Affronta una Battuta d’Arresto (−{residuo} Slancio eccedente)."
        return f"Slancio {delta:+d} → {valore}"
    valore = pgmod.cambia_indicatore(pg, bersaglio, delta)
    return f"{pgmod.NOMI_INDICATORI[bersaglio]} {delta:+d} → {valore}"


def risolvi_azione(
    pg: dict, chiave_mossa: str, scelta: Optional[str] = None, bonus: int = 0,
    brucia: bool = False, rng: Optional[random.Random] = None, *, felino: bool = False,
    arciere: bool = False, arco: bool = False, caccia: bool = False,
) -> RisultatoMossa:
    """Tira una mossa con tiro di azione e applica gli effetti automatici."""
    chiave, mossa = dati.trova_mossa(chiave_mossa)
    if chiave == SOPPORTA_DANNO:
        raise ValueError("Per Sopporta il Danno usa /danno <punti>, così il motore può aggiornare la Salute.")
    if mossa["roll_type"] != "action_roll":
        raise ValueError(f"{dati.nome_mossa(chiave)} non è una mossa con tiro di azione.")
    if chiave == "adventure/resupply" and pgmod.rifornimento_bloccato(pg):
        raise ValueError(pgmod.BLOCCO_RIFORNIMENTO)
    if caccia:
        if chiave != "adventure/resupply" or not pgmod.abilita_attiva(pg, "combat_talent/archer", 2):
            raise ValueError("Per Rifornirti cacciando serve la terza abilità di Arciere.")
        bonus += 1
    if arco or arciere:
        if felino or chiave not in MOSSE_ATTACCO_CON_ARCO or scelta not in (None, "edge"):
            raise ValueError("Per tirare con l’arco usa Colpisci o Scontrati con Scatto.")
        scelta = "edge"
    if arciere:
        if not pgmod.abilita_attiva(pg, "combat_talent/archer", 1):
            raise ValueError("Sblocca la seconda abilità di Arciere per usare la raffica.")
        if pg["indicatori"]["supply"] < 1:
            raise ValueError("Serve almeno 1 Provvista per usare la raffica di Arciere.")
    if felino:
        if chiave not in MOSSE_ATTACCO_FELINO:
            raise ValueError("Puoi mandare il felino all’attacco con Entra nella Mischia o Colpisci.")
        if not pgmod.abilita_attiva(pg, "companion/cave_lion", 1):
            raise ValueError("Per mandare il felino all’attacco devi sbloccare la seconda abilità del Leone delle caverne.")
        if scelta not in (None, "edge"):
            raise ValueError("Quando mandi il felino all’attacco, tira con Scatto.")
        valore, usato = pg["statistiche"]["edge"], "edge"
    else:
        valore, usato = _scegli_opzione(pg, mossa, scelta)
    esito = dadi.tiro_azione(valore, bonus, pg["slancio"], rng, proponi_ritiro=arciere)
    risultato = RisultatoMossa(chiave, dati.nome_mossa(chiave))
    nome_stat = pgmod.NOMI_STAT.get(usato) or pgmod.NOMI_INDICATORI[usato]
    risultato.note.append(f"+{nome_stat} ({valore})" + (f" {bonus:+d}" if bonus else ""))
    if caccia:
        risultato.note.append("Rifornimento con la caccia di Arciere.")
    if felino:
        risultato.note.append("Il felino attacca.")
    elif arciere:
        risultato.note.append("Raffica di Arciere con l’arco.")
    elif arco:
        risultato.note.append("Attacchi con l’arco.")
    if brucia and esito.bruciabile:
        esito = esito.brucia(pg["slancio"])
    if esito.slancio_bruciato:
        risultato.effetti.append(f"Slancio bruciato ({pgmod.brucia_slancio(pg)} → {pg['slancio']})")
    elif esito.esito != dadi.COLPO_FORTE and not dadi.tiro_azione_da_valori(
        esito.punteggio, esito.sfida, pg["slancio"],
    ).bruciabile:
        risultato.effetti.append(
            f"Slancio {pg['slancio']} non migliora questo tiro. Bruciandolo puoi annullare "
            "i dadi sfida con un valore inferiore allo Slancio. I dadi in parità restano validi."
        )
    risultato.bruciabile = esito.bruciabile
    risultato.esito = esito.per_registrazione()
    risultato.testo = ESITI_MOSSE[chiave.split("/")[-1]][_ESITI.index(esito.esito)]
    
    for bersaglio, delta in EFFETTI_AUTOMATICI.get(chiave, {}).get(esito.esito, []):
        risultato.effetti.append(applica_effetto(pg, bersaglio, delta))
    if caccia and esito.esito != dadi.FALLIMENTO:
        risultato.effetti.append("Arciere: " + applica_effetto(pg, SLANCIO, 1))
    if felino and esito.esito != dadi.FALLIMENTO:
        risultato.effetti.append("Leone delle caverne: " + applica_effetto(pg, SLANCIO, 2))
    if arciere:
        risultato.effetti.append("Arciere: " + applica_effetto(pg, "supply", -1))
        if esito.esito != dadi.FALLIMENTO:
            risultato.effetti.extend(("Arciere: infliggi +2 danni.", "Arciere: " + applica_effetto(pg, SLANCIO, 1)))

    return risultato


def risolvi_progresso(
    pg: dict, traccia: dict, chiave_mossa: str, rng: Optional[random.Random] = None,
) -> RisultatoMossa:
    """Tiro progresso (fulfill_your_vow, reach_your_destination, end_the_fight, ...)."""
    chiave, mossa = dati.trova_mossa(chiave_mossa)
    if mossa["roll_type"] != "progress_roll":
        raise ValueError(f"{dati.nome_mossa(chiave)} non è una mossa di progresso.")
    prevista = tracce.MOSSE_CHIUSURA.get(traccia["tipo"])
    if chiave != prevista and (prevista or chiave in tracce.MOSSE_CHIUSURA.values()):
        raise ValueError("Questa mossa di progresso non si applica al tipo di traccia selezionato.")
    esito = dadi.tiro_progresso(traccia["tacche"], rng)
    risultato = RisultatoMossa(chiave, dati.nome_mossa(chiave), esito.per_registrazione())
    risultato.testo = ESITI_MOSSE[chiave.split("/")[-1]][_ESITI.index(esito.esito)]
    risultato.note.append(f"Progresso {tracce.caselle_piene(traccia)}/10 su {traccia['nome']}")
    if esito.esito != dadi.FALLIMENTO:
        traccia["completata"] = True
        risultato.effetti.append(f"Traccia «{traccia['nome']}» completata")
        if chiave == "quest/fulfill_your_vow":
            xp = XP_VOTO[traccia["rango"]][0 if esito.esito == dadi.COLPO_FORTE else 1]
            pgmod.guadagna_xp(pg, xp)
            risultato.effetti.append(f"XP +{xp}")
    return risultato


def menu_mosse(pg: dict, iniziativa: str | None) -> list[dict]:
    """Usa i comandi del motore anche per le mosse che non passano da /mossa."""
    speciali = {
        SOPPORTA_DANNO: {"command": "/danno", "input": "Punti di danno"},
        SOPPORTA_STRESS: {"command": "/stress", "input": "Punti di stress"},
        "quest/swear_an_iron_vow": {"command": "/giuramento", "input": "Testo del giuramento",
                                   "choices": [nome for nome, _ in tracce.RANGHI.values()], "field": "Grado"},
        "fate/pay_the_price": {"command": "/prezzo"},
        "fate/ask_the_oracle": {"command": "/si", "field": "Probabilità", "choices": list(oracoli.PROBABILITA)},
        "quest/advance": {"button": "Avanza", "advance": True},
        "suffer/out_of_supply": {"note": "Si attiva quando le Provviste scendono a zero."},
        "suffer/face_a_setback": {"note": "Si attiva quando perdi Slancio sotto il minimo."},
        "relationship/aid_your_ally": {"note": "Il trasferimento del vantaggio a un alleato richiede gestione manuale."},
        "quest/forsake_your_vow": {"command": "/tracce", "button": "Tracce",
                                   "note": "Puoi rinunciare dopo un tiro di completamento fallito."},
    }
    for chiave in (*tracce.MOSSE_CHIUSURA.values(), "quest/reach_a_milestone"):
        speciali[chiave] = {"command": "/tracce", "button": "Tracce"}
    if pgmod.rifornimento_bloccato(pg):
        speciali["adventure/resupply"] = {"note": pgmod.BLOCCO_RIFORNIMENTO}
    if iniziativa == "fuori":
        for chiave in MOSSE_ATTACCO_CON_ARCO:
            speciali[chiave] = {"note": "Prima usa Entra nella Mischia."}
    elif iniziativa == "personaggio":
        speciali["combat/clash"] = {"note": "Hai l’iniziativa. Usa Colpisci."}
    elif iniziativa == "nemico":
        speciali["combat/strike"] = {"note": "Il nemico ha l’iniziativa. Usa Scontrati."}

    righe = []
    for chiave, mossa in dati.elenca_mosse().items():
        nome = dati.nome_mossa(chiave)
        voce = {"name": nome, "type": _TIPI_TIRO.get(mossa["roll_type"], "senza tiro")}
        if chiave in speciali:
            voce.update(speciali[chiave])
        elif mossa["roll_type"] == "action_roll":
            voce["command"] = "/mossa " + nome
            stats = [pgmod.NOMI_STAT[o["stat"]] for o in dati.opzioni_tiro(mossa) if o["using"] == "stat"]
            if chiave == "adventure/heal":
                voce["note"] = "Cura te stesso."
            elif len(stats) > 1:
                voce.update(field="Statistica", choices=stats)
        else:
            voce["note"] = "Nessun comando dedicato."
        righe.append(voce)
    return righe


def elenca_mosse_testo() -> str:
    righe = []
    for chiave, mossa in dati.elenca_mosse().items():
        righe.append(f"{dati.nome_mossa(chiave)} ({_TIPI_TIRO.get(mossa['roll_type'], 'senza tiro')}) — {chiave}")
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
    (10, "mortale", "Il danno è mortale. Affronta la morte."),
    (20, "morente", "Stai morendo. Devi essere curato entro un’ora o due, oppure Affrontare la morte."),
    (35, "privo_sensi", "Sei privo di sensi. Se sei alla mercé di un nemico spietato, Affronta la morte."),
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
    rng: Optional[random.Random] = None, *, rinvia_scelta: bool = False, bonus: int = 0,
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

    chiave, _ = dati.trova_mossa("endure_harm")
    risultato = RisultatoMossa(chiave, dati.nome_mossa(chiave))
    ind = pg["indicatori"]

    perso = min(danno, ind["health"])
    residuo = danno - perso
    if perso:
        risultato.effetti.append(applica_effetto(pg, "health", -perso))
    if residuo:
        risultato.effetti.append(applica_effetto(pg, SLANCIO, -residuo))

    forza, salute = pg["statistiche"]["iron"], ind["health"]
    usato, valore = ("iron", forza) if forza >= salute else ("health", salute)
    esito = dadi.tiro_azione(valore, bonus, pg["slancio"], rng)
    if esito.slancio_bruciato:
        risultato.effetti.append(f"Slancio bruciato ({pgmod.brucia_slancio(pg)} → {pg['slancio']})")
    risultato.esito = esito.per_registrazione()
    risultato.note.append(f"+{'Ferro' if usato == 'iron' else 'Salute'} ({valore})")
    if bonus:
        risultato.note.append(f"{bonus:+d}")
    risultato.testo = ESITI_MOSSE["endure_harm"][_ESITI.index(esito.esito)]

    if esito.esito == dadi.COLPO_FORTE:
        if rinvia_scelta:
            return risultato
        if scelta_forte == "salute" and ind["health"] > 0:
            risultato.effetti.append(applica_effetto(pg, SLANCIO, -1))
            risultato.effetti.append(applica_effetto(pg, "health", +1))
        else:
            risultato.effetti.append(applica_effetto(pg, SLANCIO, +1))
    elif esito.esito == dadi.FALLIMENTO:
        risultato.effetti.append(applica_effetto(pg, SLANCIO, -1))
        if ind["health"] == 0 and not rinvia_scelta:
            _conseguenza_a_zero(pg, risultato, su_zero, rng)
    return risultato


def risolvi_resistenza_stress(pg: dict, stress: int, rng, *, rinvia_scelta: bool = False, bonus: int = 0) -> RisultatoMossa:
    if stress < 1:
        raise ValueError("Lo stress deve essere almeno 1.")
    perso = min(stress, pg["indicatori"]["spirit"])
    costo = [applica_effetto(pg, "spirit", -perso)]
    if stress > perso:
        costo.append(applica_effetto(pg, SLANCIO, -(stress - perso)))
    scelta = "heart" if pg["statistiche"]["heart"] >= pg["indicatori"]["spirit"] else "spirit"
    risultato = risolvi_azione(pg, "endure_stress", scelta, bonus, rng=rng)
    esito = risultato.esito["esito"]
    risultato.testo = "Sopporti lo stress e prosegui."
    if esito == dadi.COLPO_FORTE and not rinvia_scelta:
        risultato.effetti.append(applica_effetto(pg, SLANCIO, 1))
    if esito == dadi.FALLIMENTO:
        risultato.testo = "Lo stress ti costa ulteriore Slancio."
    if esito == dadi.FALLIMENTO and pg["indicatori"]["spirit"] == 0 and not rinvia_scelta:
        for impatto, nome in (("shaken", "Sconvolto"), ("corrupted", "Corrotto")):
            if not pg["impatti"][impatto]:
                pgmod.imposta_impatto(pg, impatto)
                risultato.effetti.append(f"Debolezza segnata: {nome}.")
                break
        else:
            risultato.testo = "Tira sulla tabella Sopporta lo Stress con /oracolo moves/endure_stress."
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
        risultato.effetti.append(f"Debolezza segnata: {pgmod.NOMI_IMPATTI[IMPATTO_DANNO[scelta_effettiva]]}")
        return
    tiro, codice, testo = tira_conseguenza(rng)
    risultato.effetti.append(f"Tabella conseguenze (d100 = {tiro}): {testo}")
    if codice == "mortale":
        risultato.note.append("Devi Affrontare la morte (usa /morte se il fallimento è confermato).")
    elif codice == "morente":
        risultato.note.append("Devi essere curato entro un’ora o due, oppure Affrontare la morte.")
    elif codice == "privo_sensi":
        risultato.note.append("Sei privo di sensi. Se sei alla mercé di un nemico spietato, Affronta la morte.")
    elif codice == "stordito":
        risultato.note.append("Sei stordito: se compi uno sforzo prima di una pausa, tira di nuovo sulla tabella.")
