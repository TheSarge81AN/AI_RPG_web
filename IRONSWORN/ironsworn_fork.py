"""Modulo principale del motore di regole e ambientazione basato su Ironsworn.

Questo file e il punto d'ingresso del nuovo motore: i moduli successivi
(personaggi, voti, progressi, oracoli, ambientazione, integrazione web/IA)
verranno aggiunti accanto a questo file e orchestrati da qui.

Moduli: ironsworn_dadi (tiri), ironsworn_dati (Datasworn), ironsworn_personaggio,
ironsworn_tracce, ironsworn_mosse, ironsworn_oracoli, ironsworn_sessione (comandi e prompt DM).
"""

from __future__ import annotations

import os
import sys
from typing import Optional

from IRONSWORN import ironsworn_dadi as dadi
from IRONSWORN import ironsworn_dati as dati
from IRONSWORN import ironsworn_mosse as mosse
from IRONSWORN import ironsworn_oracoli as oracoli
from IRONSWORN import ironsworn_personaggio as personaggio
from IRONSWORN import ironsworn_sessione as sessione
from IRONSWORN import ironsworn_tracce as tracce
from IRONSWORN.ironsworn_dadi import (  # noqa: F401  (API pubblica del motore)
    COLPO_DEBOLE, COLPO_FORTE, FALLIMENTO, SLANCIO_INIZIALE, SLANCIO_MAX, SLANCIO_MIN,
    EsitoAzione, limita_slancio, tiro_azione, tiro_progresso, valuta,
)
from IRONSWORN.ironsworn_dati import DATASWORN_DIR, DATASWORN_REPO, DATASWORN_RULESETS, carica_datasworn  # noqa: F401

VERSIONE = "0.2.0"

MOTORE_DND = "dnd"
MOTORE_IRONSWORN = "ironsworn"
MOTORI = {
    MOTORE_DND: "D&D Scatola Rossa (BECMI)",
    MOTORE_IRONSWORN: "Ironsworn",
}
CARTELLE_MODULI = {
    MOTORE_DND: "moduli_pdf",
    MOTORE_IRONSWORN: "moduli_ironsworn_pdf",
}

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
MOTORI_DISPONIBILI = (MOTORE_DND, MOTORE_IRONSWORN)



def motore_valido(motore: str) -> bool:
    return motore in MOTORI


def motore_disponibile(motore: str) -> bool:
    return motore in MOTORI_DISPONIBILI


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
