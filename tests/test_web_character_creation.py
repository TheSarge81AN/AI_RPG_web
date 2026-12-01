import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from web_py.web_character_creation import (
    applica_tiri_becmi_web,
    crea_personaggio_web,
    genera_tiri_becmi_web,
    valida_assegnazione_web,
)


def test_assegnazione_tiri_autenticati_con_risultati_uguali(monkeypatch):
    tiri = [15, 13, 13, 10, 9, 8]
    monkeypatch.setattr("character_creation.genera_tiri_becmi", lambda: tiri)
    risultato = genera_tiri_becmi_web("sessione-uno")
    assegnazione = dict(zip(risultato["caratteristiche"], [13, 9, 8, 15, 13, 10]))
    payload = {**risultato, "assegnazione": assegnazione}

    personaggio = applica_tiri_becmi_web({"nome": "Elara"}, payload, "sessione-uno")
    assert personaggio["nome"] == "Elara"
    assert {caratteristica: personaggio[caratteristica] for caratteristica in assegnazione} == assegnazione

    with pytest.raises(ValueError, match="Tiri non validi"):
        applica_tiri_becmi_web({}, payload, "sessione-due")
    with pytest.raises(ValueError, match="Tiri non validi"):
        applica_tiri_becmi_web({}, {**payload, "tiri": [18, *tiri[1:]]}, "sessione-uno")
    with pytest.raises(ValueError, match="non corrisponde a un tiro disponibile"):
        applica_tiri_becmi_web(
            {}, {**payload, "assegnazione": {**assegnazione, "carisma": 13}}, "sessione-uno"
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
