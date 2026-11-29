"""Modulo principale del motore di regole e ambientazione basato su Ironsworn.

Questo file e il punto d'ingresso del nuovo motore: i moduli successivi
(personaggi, voti, progressi, oracoli, ambientazione, integrazione web/IA)
verranno aggiunti accanto a questo file e orchestrati da qui.

Per ora espone il nucleo meccanico: tiro azione, tiro progresso e slancio.
"""

from __future__ import annotations

import json
import os
import random
import sys
from dataclasses import dataclass
from typing import Optional

VERSIONE = "0.1.0"

MOTORE_DND = "dnd"
MOTORE_IRONSWORN = "ironsworn"
MOTORI = {
    MOTORE_DND: "D&D Scatola Rossa (BECMI)",
    MOTORE_IRONSWORN: "Ironsworn (in sviluppo)",
}
CARTELLE_MODULI = {
    MOTORE_DND: "moduli_pdf",
    MOTORE_IRONSWORN: "moduli_ironsworn_pdf",
}
DATASWORN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor", "datasworn", "datasworn")
DATASWORN_REPO = "https://github.com/rsek/datasworn"
DATASWORN_RULESETS = ("classic", "delve", "starforged")

# Modello di regole e fonte/copyright mostrati nella barra del titolo.
INFO_MOTORI = {
    MOTORE_DND: {
        "modello": "BECMI (Scatola Rossa) con adattamenti SRD 5.2.1",
        "fonte": (
            "Regole BECMI, Basic Fantasy RPG (CC BY-SA 4.0) e SRD 5.2.1 di Wizards of the Coast LLC "
            "(CC BY 4.0, https://www.dndbeyond.com/srd)"
        ),
    },
    MOTORE_IRONSWORN: {
        "modello": "Ironsworn",
        "fonte": (
            "Ironsworn di Shawn Tomkin (CC BY 4.0, https://ironswornrpg.com), "
            f"dati Datasworn di rsek ({DATASWORN_REPO})"
        ),
    },
}
MOTORI_DISPONIBILI = (MOTORE_DND,)

STATISTICHE = ("ferro", "sangue", "ombra", "spirito", "cuore")
SLANCIO_MIN, SLANCIO_MAX, SLANCIO_INIZIALE = -6, 10, 2

COLPO_FORTE = "colpo_forte"
COLPO_DEBOLE = "colpo_debole"
FALLIMENTO = "fallimento"


@dataclass
class EsitoAzione:
    """Risultato di un tiro azione o di un tiro progresso."""

    dado_azione: Optional[int]
    modificatore: int
    punteggio: int
    sfida: tuple[int, int]
    esito: str
    coincidenza: bool

    @property
    def descrizione(self) -> str:
        nomi = {COLPO_FORTE: "Colpo forte", COLPO_DEBOLE: "Colpo debole", FALLIMENTO: "Fallimento"}
        testo = nomi[self.esito]
        return f"{testo} (coincidenza)" if self.coincidenza else testo


def valuta(punteggio: int, sfida: tuple[int, int]) -> str:
    """Confronta il punteggio con i due dadi sfida: batterne due e un colpo forte."""
    battuti = sum(1 for d in sfida if punteggio > d)
    return (FALLIMENTO, COLPO_DEBOLE, COLPO_FORTE)[battuti]


def tira_sfida(rng: random.Random) -> tuple[int, int]:
    return rng.randint(1, 10), rng.randint(1, 10)


def tiro_azione(
    statistica: int,
    bonus: int = 0,
    slancio: int = 0,
    rng: Optional[random.Random] = None,
) -> EsitoAzione:
    """d6 + statistica + bonus (max 10) contro 2d10; lo slancio negativo annulla un 6 dell'azione se uguale al suo valore assoluto."""
    rng = rng or random
    dado = rng.randint(1, 6)
    effettivo = 0 if slancio < 0 and dado == abs(slancio) else dado
    punteggio = min(10, effettivo + statistica + bonus)
    sfida = tira_sfida(rng)
    return EsitoAzione(dado, statistica + bonus, punteggio, sfida, valuta(punteggio, sfida), sfida[0] == sfida[1])


def tiro_progresso(
    segni: int, rng: Optional[random.Random] = None
) -> EsitoAzione:
    """Il punteggio e il numero di caselle riempite (segni // 4), senza dado azione."""
    rng = rng or random
    punteggio = min(10, segni // 4)
    sfida = tira_sfida(rng)
    return EsitoAzione(None, 0, punteggio, sfida, valuta(punteggio, sfida), sfida[0] == sfida[1])


def limita_slancio(valore: int) -> int:
    return max(SLANCIO_MIN, min(SLANCIO_MAX, valore))


def motore_valido(motore: str) -> bool:
    return motore in MOTORI


def motore_disponibile(motore: str) -> bool:
    return motore in MOTORI_DISPONIBILI


def carica_datasworn(ruleset: str = "classic") -> dict:
    """Carica un ruleset JSON dal repository Datasworn (submodule in vendor/datasworn)."""
    if ruleset not in DATASWORN_RULESETS:
        raise ValueError(f"Ruleset Datasworn sconosciuto: {ruleset}")
    percorso = os.path.join(DATASWORN_DIR, ruleset, f"{ruleset}.json")
    if not os.path.isfile(percorso):
        raise FileNotFoundError(
            "Datasworn non trovato: esegui 'git submodule update --init' per scaricare "
            f"{DATASWORN_REPO}"
        )
    with open(percorso, encoding="utf-8") as f:
        return json.load(f)


def elenca_moduli(motore: str) -> list[str]:
    """PDF presenti nella cartella delle avventure del motore indicato."""
    cartella = CARTELLE_MODULI[motore]
    os.makedirs(cartella, exist_ok=True)
    return sorted(
        f for f in os.listdir(cartella)
        if f.lower().endswith(".pdf") and os.path.isfile(os.path.join(cartella, f))
    )


def main(argv: Optional[list[str]] = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("-v", "--version"):
        print(f"ironsworn_fork {VERSIONE}")
        return 0
    esito = tiro_azione(statistica=2, slancio=SLANCIO_INIZIALE)
    print(f"Tiro di prova: {esito.punteggio} vs {esito.sfida} -> {esito.descrizione}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
