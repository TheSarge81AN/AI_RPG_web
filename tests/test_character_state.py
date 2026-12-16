import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from character_state import (
    aggiungi_oggetto,
    contiene_oggetto,
    normalizza_nome,
    rimuovi_oggetto,
    slot_rimanenti,
    stato_personaggio,
    valida_personaggio,
    valida_slot_incantesimi,
)


@pytest.fixture
def personaggio_valido():
    return {
        "nome": "Emanuele",
        "classe": "Guerriero",
        "livello": 1,
        "pf_attuali": 10,
        "pf_max": 12,
        "ca": 3,
        "forza": 15,
        "intelligenza": 9,
        "saggezza": 10,
        "destrezza": 13,
        "costituzione": 14,
        "carisma": 11,
        "equip": ["Spada lunga", "Zaino"],
        "incantesimi_memorizzati": [],
        "slot_usati": {},
        "deceduto": False,
    }


def test_normalizza_nome_con_parentesi_e_spazi():
    assert normalizza_nome("  [ Emanuele ]  ") == "Emanuele"
    assert normalizza_nome("Emanuele   Colo'") == "Emanuele Colo'"
    assert normalizza_nome(None) == ""


def test_personaggio_valido(personaggio_valido):
    valida, errori = valida_personaggio(personaggio_valido)

    assert valida
    assert errori == []


def test_personaggio_senza_campi_obbligatori():
    valida, errori = valida_personaggio({})

    assert not valida
    for campo in ("nome", "classe", "livello", "pf_attuali", "pf_max"):
        assert any(campo in errore for errore in errori)


def test_livello_non_valido(personaggio_valido):
    personaggio_valido["livello"] = 0
    valida, errori = valida_personaggio(personaggio_valido)

    assert not valida
    assert any("livello" in errore.lower() for errore in errori)


def test_pf_attuali_superiori_ai_massimi(personaggio_valido):
    personaggio_valido["pf_attuali"] = 13
    valida, errori = valida_personaggio(personaggio_valido)

    assert not valida
    assert any("superare" in errore for errore in errori)


def test_pf_negativi_non_ammessi(personaggio_valido):
    personaggio_valido["pf_attuali"] = -1
    valida, errori = valida_personaggio(personaggio_valido)

    assert not valida
    assert any("negativi" in errore for errore in errori)


@pytest.mark.parametrize(
    "campo,valore",
    [
        ("forza", 2),
        ("forza", 19),
        ("intelligenza", 0),
        ("saggezza", 25),
        ("destrezza", 1),
        ("costituzione", 20),
        ("carisma", 2),
    ],
)
def test_caratteristiche_fuori_intervallo(personaggio_valido, campo, valore):
    personaggio_valido[campo] = valore
    valida, errori = valida_personaggio(personaggio_valido)

    assert not valida
    assert any(campo.lower() in errore.lower() for errore in errori)


def test_contiene_oggetto_case_insensitive():
    inventario = ["Spada lunga", "Zaino"]

    assert contiene_oggetto(inventario, "spada lunga")
    assert contiene_oggetto(inventario, "[Zaino]")
    assert not contiene_oggetto(inventario, "Arco corto")


def test_aggiungi_oggetto_valido():
    inventario, aggiunto, messaggio = aggiungi_oggetto(
        ["Spada lunga"],
        "Arco corto",
    )

    assert aggiunto
    assert "Arco corto" in inventario
    assert "aggiunto" in messaggio


def test_aggiungi_oggetto_duplicato():
    inventario, aggiunto, messaggio = aggiungi_oggetto(
        ["Spada lunga"],
        "[spada lunga]",
    )

    assert not aggiunto
    assert inventario.count("Spada lunga") == 1
    assert "già presente" in messaggio


def test_aggiungi_oggetto_vuoto():
    inventario, aggiunto, messaggio = aggiungi_oggetto([], "   ")

    assert not aggiunto
    assert inventario == []
    assert "obbligatorio" in messaggio


def test_rimuovi_oggetto_presente():
    inventario, rimosso, messaggio = rimuovi_oggetto(
        ["Spada lunga", "Zaino"],
        "[spada lunga]",
    )

    assert rimosso
    assert inventario == ["Zaino"]
    assert "rimosso" in messaggio


def test_rimuovi_oggetto_assente():
    inventario, rimosso, messaggio = rimuovi_oggetto(
        ["Zaino"],
        "Arco corto",
    )

    assert not rimosso
    assert inventario == ["Zaino"]
    assert "non è presente" in messaggio


def test_slot_validi():
    valida, errori = valida_slot_incantesimi(
        {"1": 2, "2": 1},
        {"1": 1, "2": 0},
    )

    assert valida
    assert errori == []


def test_slot_usati_eccessivi():
    valida, errori = valida_slot_incantesimi(
        {"1": 2},
        {"1": 3},
    )

    assert not valida
    assert any("usati 3" in errore for errore in errori)


def test_slot_usati_negativi():
    valida, errori = valida_slot_incantesimi(
        {"1": 2},
        {"1": -1},
    )

    assert not valida
    assert any("negativi" in errore for errore in errori)


def test_slot_non_interi():
    valida, errori = valida_slot_incantesimi(
        {"1": 2},
        {"1": "due"},
    )

    assert not valida
    assert any("interi" in errore for errore in errori)


def test_slot_rimanenti():
    rimanenti = slot_rimanenti(
        {"1": 3, "2": 2},
        {"1": 1, "2": 2},
    )

    assert rimanenti == {"1": 2, "2": 0}


def test_stato_personaggio_completo(personaggio_valido):
    stato = stato_personaggio(personaggio_valido)

    assert stato["nome"] == "Emanuele"
    assert stato["classe"] == "Guerriero"
    assert stato["livello"] == 1
    assert stato["pf_attuali"] == 10
    assert stato["pf_max"] == 12
    assert stato["pf_percentuale"] == 83
    assert stato["inventario"] == ["Spada lunga", "Zaino"]
    assert stato["deceduto"] is False


def test_stato_personaggio_senza_pf_max_non_genera_errore():
    stato = stato_personaggio({"nome": "Emanuele", "pf_attuali": 0})

    assert stato["pf_percentuale"] == 0
