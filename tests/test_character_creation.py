import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from character_creation import (
    applica_assegnazione,
    crea_personaggio_becmi_flessibile,
    genera_tiri_becmi,
    tira_3d6,
    valida_assegnazione,
)


def roller_fisso(valori):
    valori = list(valori)
    indice = 0

    def lancia():
        nonlocal indice
        valore = valori[indice]
        indice += 1
        return valore

    return lancia


def test_tira_3d6_con_roller_fisso():
    roller = roller_fisso([1, 2, 3])
    assert tira_3d6(roller) == 6


def test_genera_tiri_becmi_con_roller_fisso():
    roller = roller_fisso([1, 1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 4, 5, 5, 5, 6, 6, 6])
    tiri = genera_tiri_becmi(roller)

    assert tiri == [3, 6, 9, 12, 15, 18]


def test_assegnazione_valida():
    tiri = [15, 13, 11, 10, 9, 8]
    assegnazione = {
        "forza": 15,
        "intelligenza": 9,
        "saggezza": 10,
        "destrezza": 11,
        "costituzione": 13,
        "carisma": 8,
    }

    valida, errori = valida_assegnazione(tiri, assegnazione)

    assert valida
    assert errori == []


def test_assegnazione_con_valori_duplicati_valida():
    tiri = [10, 10, 10, 10, 10, 10]
    assegnazione = {
        "forza": 10,
        "intelligenza": 10,
        "saggezza": 10,
        "destrezza": 10,
        "costituzione": 10,
        "carisma": 10,
    }

    valida, errori = valida_assegnazione(tiri, assegnazione)

    assert valida
    assert errori == []


def test_assegnazione_con_caratteristica_mancante():
    tiri = [15, 13, 11, 10, 9, 8]
    assegnazione = {
        "forza": 15,
        "intelligenza": 9,
        "saggezza": 10,
        "destrezza": 11,
        "costituzione": 13,
    }

    valida, errori = valida_assegnazione(tiri, assegnazione)

    assert not valida
    assert any("carisma" in errore for errore in errori)


def test_assegnazione_con_valore_non_disponibile():
    tiri = [15, 13, 11, 10, 9, 8]
    assegnazione = {
        "forza": 15,
        "intelligenza": 9,
        "saggezza": 10,
        "destrezza": 11,
        "costituzione": 13,
        "carisma": 7,
    }

    valida, errori = valida_assegnazione(tiri, assegnazione)

    assert not valida
    assert any("non corrisponde" in errore for errore in errori)


def test_assegnazione_con_tiro_non_usato():
    tiri = [15, 13, 11, 10, 9, 8]
    assegnazione = {
        "forza": 15,
        "intelligenza": 9,
        "saggezza": 10,
        "destrezza": 11,
        "costituzione": 13,
        "carisma": 8,
    }
    tiri.append(12)

    valida, errori = valida_assegnazione(tiri, assegnazione)

    assert not valida
    assert any("6 tiri" in errore for errore in errori)


def test_assegnazione_con_valore_fuori_intervallo():
    tiri = [15, 13, 11, 10, 9, 8]
    assegnazione = {
        "forza": 15,
        "intelligenza": 9,
        "saggezza": 10,
        "destrezza": 11,
        "costituzione": 13,
        "carisma": 2,
    }

    valida, errori = valida_assegnazione(tiri, assegnazione)

    assert not valida
    assert any("3 e 18" in errore for errore in errori)


def test_applica_assegnazione_valida():
    tiri = [15, 13, 11, 10, 9, 8]
    assegnazione = {
        "forza": 15,
        "intelligenza": 9,
        "saggezza": 10,
        "destrezza": 11,
        "costituzione": 13,
        "carisma": 8,
    }

    personaggio, valida, errori = applica_assegnazione({}, tiri, assegnazione)

    assert valida
    assert errori == []
    assert personaggio["forza"] == 15
    assert personaggio["intelligenza"] == 9
    assert personaggio["saggezza"] == 10
    assert personaggio["destrezza"] == 11
    assert personaggio["costituzione"] == 13
    assert personaggio["carisma"] == 8
    assert personaggio["metodo_generazione"] == "becmi_flessibile_3d6"
    assert personaggio["tiri_caratteristiche"] == tiri


def test_applica_assegnazione_non_valida_non_modifica():
    tiri = [15, 13, 11, 10, 9, 8]
    assegnazione = {
        "forza": 15,
        "intelligenza": 9,
        "saggezza": 10,
        "destrezza": 11,
        "costituzione": 13,
        "carisma": 7,
    }

    personaggio, valida, errori = applica_assegnazione({}, tiri, assegnazione)

    assert not valida
    assert errori
    assert "forza" not in personaggio


def test_crea_personaggio_becmi_flessibile():
    tiri = [15, 13, 11, 10, 9, 8]
    assegnazione = {
        "forza": 15,
        "intelligenza": 9,
        "saggezza": 10,
        "destrezza": 11,
        "costituzione": 13,
        "carisma": 8,
    }

    personaggio, errori = crea_personaggio_becmi_flessibile(
        "Emanuele",
        "Guerriero",
        tiri,
        assegnazione,
    )

    assert errori == []
    assert personaggio is not None
    assert personaggio["nome"] == "Emanuele"
    assert personaggio["classe"] == "Guerriero"
    assert personaggio["livello"] == 1
    assert personaggio["forza"] == 15
    assert personaggio["metodo_generazione"] == "becmi_flessibile_3d6"


def test_crea_personaggio_con_assegnazione_non_valida():
    tiri = [15, 13, 11, 10, 9, 8]
    assegnazione = {
        "forza": 15,
        "intelligenza": 9,
        "saggezza": 10,
        "destrezza": 11,
        "costituzione": 13,
        "carisma": 7,
    }

    personaggio, errori = crea_personaggio_becmi_flessibile(
        "Emanuele",
        "Guerriero",
        tiri,
        assegnazione,
    )

    assert personaggio is None
    assert errori
