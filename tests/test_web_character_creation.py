import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from web_py.web_character_creation import (
    crea_personaggio_web,
    genera_tiri_becmi_web,
    valida_assegnazione_web,
)


def test_genera_tiri_becmi_web():
    risultato = genera_tiri_becmi_web()

    assert risultato["metodo"] == "becmi_flessibile_3d6"
    assert len(risultato["tiri"]) == 6
    assert risultato["caratteristiche"] == [
        "forza",
        "intelligenza",
        "saggezza",
        "destrezza",
        "costituzione",
        "carisma",
    ]


def test_valida_assegnazione_web_valida():
    payload = {
        "tiri": [15, 13, 11, 10, 9, 8],
        "assegnazione": {
            "forza": 15,
            "intelligenza": 9,
            "saggezza": 10,
            "destrezza": 11,
            "costituzione": 13,
            "carisma": 8,
        },
    }

    risultato = valida_assegnazione_web(payload)

    assert risultato["valida"] is True
    assert risultato["errori"] == []


def test_valida_assegnazione_web_non_valida():
    payload = {
        "tiri": [15, 13, 11, 10, 9, 8],
        "assegnazione": {
            "forza": 15,
            "intelligenza": 9,
            "saggezza": 10,
            "destrezza": 11,
            "costituzione": 13,
            "carisma": 7,
        },
    }

    risultato = valida_assegnazione_web(payload)

    assert risultato["valida"] is False
    assert risultato["errori"]


def test_crea_personaggio_web_valido():
    payload = {
        "nome": "Emanuele",
        "classe": "Guerriero",
        "tiri": [15, 13, 11, 10, 9, 8],
        "assegnazione": {
            "forza": 15,
            "intelligenza": 9,
            "saggezza": 10,
            "destrezza": 11,
            "costituzione": 13,
            "carisma": 8,
        },
    }

    risultato = crea_personaggio_web(payload)

    assert risultato["creato"] is True
    assert risultato["errori"] == []
    assert risultato["personaggio"]["nome"] == "Emanuele"
    assert risultato["personaggio"]["forza"] == 15


def test_crea_personaggio_web_non_valido():
    payload = {
        "nome": "Emanuele",
        "classe": "Guerriero",
        "tiri": [15, 13, 11, 10, 9, 8],
        "assegnazione": {
            "forza": 15,
            "intelligenza": 9,
            "saggezza": 10,
            "destrezza": 11,
            "costituzione": 13,
            "carisma": 7,
        },
    }

    risultato = crea_personaggio_web(payload)

    assert risultato["creato"] is False
    assert risultato["errori"]
    assert risultato["personaggio"] is None
