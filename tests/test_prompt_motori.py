"""Verifica che BECMI e Ironsworn usino prompt separati."""

from dnd_fork import costruisci_system_prompt
from IRONSWORN import ironsworn_avventura
from BECMI import becmi_bestiario


def _eroe_becmi():
    return {
        "nome": "Valen",
        "classe": "Guerriero",
        "livello": 1,
        "allineamento": "Legale",
        "fascia_becmi": "BASIC",
        "forza": 16,
        "intelligenza": 10,
        "saggezza": 10,
        "destrezza": 12,
        "costituzione": 14,
        "carisma": 10,
        "pf_attuali": 8,
        "pf_max": 8,
        "ca": 12,
        "attacco": "Spada lunga 1d8",
        "ts": "14",
        "abilita_classe": "",
        "equip": [],
        "mo": 0,
        "pe": 0,
        "incantesimi_memorizzati": [],
        "slot_usati": {},
    }


def _avventura_becmi():
    return {
        "id": "becmi-test",
        "titolo": "Prova BECMI",
        "modulo_pdf": "",
        "modulo_testo": "",
        "stato_dungeon": {
            "motore": "dnd",
            "modalita_gioco": "interattiva",
            "ricompense_versione": 1,
            "regole_aggiuntive": [],
        },
    }


def test_prompt_becmi_contiene_bestiario_becmi():
    eroe = _eroe_becmi()
    avventura = _avventura_becmi()

    prompt = costruisci_system_prompt([eroe], avventura)
    atteso = becmi_bestiario.blocco_prompt([eroe["livello"]])

    assert atteso
    assert atteso in prompt


def test_prompt_ironsworn_non_usa_bestiario_becmi():
    avventura = {
        "id": "ironsworn-test",
        "titolo": "Prova Ironsworn",
        "modulo_pdf": "",
        "modulo_testo": "",
        "stato_dungeon": {
            "motore": "ironsworn",
            "tracce": [],
        },
    }
    party = []

    prompt = ironsworn_avventura.prompt_sistema(avventura, party)
    becmi = becmi_bestiario.blocco_prompt([1])

    assert prompt
    assert becmi not in prompt