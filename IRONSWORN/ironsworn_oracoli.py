"""Oracoli Ironsworn: tabelle Datasworn e domande sì/no ("Ask the Oracle")."""

from __future__ import annotations

import random
from typing import Optional

from IRONSWORN import ironsworn_dati as dati
from IRONSWORN.ironsworn_oracoli_it import NOMI_ORACOLI, RIGHE_ORACOLI

PROBABILITA = {
    "quasi_certo": 90, "probabile": 75, "50/50": 50, "improbabile": 25, "poco_probabile": 10,
}
ALIAS_PROBABILITA = {
    "almost_certain": "quasi_certo", "likely": "probabile", "50_50": "50/50", "5050": "50/50",
    "unlikely": "improbabile", "small_chance": "poco_probabile",
}


def _dado(rng, dado: str) -> int:
    facce = int(dado.lower().split("d")[1])
    return rng.randint(1, facce)


def trova_oracolo(nome: str) -> tuple[str, dict]:
    """Trova un oracolo per percorso completo, chiave breve univoca o prefisso."""
    cerca = nome.strip().lower().replace(" ", "_")
    oracoli = dati.elenca_oracoli()
    if cerca in oracoli:
        return cerca, oracoli[cerca]
    titolo = nome.strip().casefold().replace("’", "'")
    compatibilita = {
        "resistere al danno": "moves/endure_harm",
        "resistere allo stress": "moves/endure_stress",
        "pagare il prezzo": "moves/pay_the_price",
        "rango della sfida": "turning_point/challenge_rank",
    }
    if titolo in compatibilita:
        percorso = compatibilita[titolo]
        return percorso, oracoli[percorso]
    for percorso, nome_it in NOMI_ORACOLI.items():
        if nome_it.casefold().replace("’", "'") == titolo:
            return percorso, oracoli[percorso]
    esatte = [(p, o) for p, o in oracoli.items() if p.split("/")[-1] == cerca]
    if len(esatte) == 1:
        return esatte[0]
    prefisso = [(p, o) for p, o in oracoli.items() if p.startswith(cerca) or p.split("/")[-1].startswith(cerca)]
    if len(prefisso) == 1:
        return prefisso[0]
    raise KeyError(f"Oracolo sconosciuto o ambiguo: {nome}")


def tira_oracolo(nome: str, rng: Optional[random.Random] = None) -> dict:
    """Tira su una tabella: restituisce percorso, tiro e testo del risultato."""
    generatore = rng or random
    percorso, oracolo = trova_oracolo(nome)
    tiro = _dado(generatore, oracolo["dice"])
    # Si usano gli intervalli Datasworn. In Paga il Prezzo lo SRD italiano
    # assegna il 77 allo stress. Datasworn lo assegna a una complicazione.
    for indice, riga in enumerate(oracolo["rows"]):
        if riga["min"] <= tiro <= riga["max"]:
            testo = dati.pulisci_testo(riga["text"]) if percorso == "name/elf" else RIGHE_ORACOLI[percorso][indice]
            return {"oracolo": percorso, "nome": NOMI_ORACOLI[percorso], "tiro": tiro, "testo": testo}
    raise ValueError(f"Nessuna riga per il tiro {tiro} in {percorso}")


def chiedi_oracolo(probabilita: str = "50/50", rng: Optional[random.Random] = None) -> dict:
    """Domanda sì/no: sì se il d100 è <= alla percentuale; doppie (11, 22...) indicano un'eccezione."""
    generatore = rng or random
    chiave = ALIAS_PROBABILITA.get(probabilita.strip().lower(), probabilita.strip().lower())
    if chiave not in PROBABILITA:
        raise ValueError(f"Probabilità sconosciuta: {probabilita}. Usa {', '.join(PROBABILITA)}")
    soglia = PROBABILITA[chiave]
    tiro = generatore.randint(1, 100)
    doppia = tiro < 100 and tiro % 11 == 0
    return {"probabilita": chiave, "soglia": soglia, "tiro": tiro, "si": tiro <= soglia, "coincidenza": doppia}
