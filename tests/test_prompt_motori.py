"""Verifica che BECMI e Ironsworn usino prompt separati."""

import dnd_fork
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


def _eroe(nome, livello, deceduto=False):
    _, eroe = dnd_fork.normalizza_personaggio_json(nome, {"livello": livello})
    eroe["deceduto"] = deceduto
    return eroe


def test_bestiario_becmi_conta_solo_gli_eroi_vivi(monkeypatch):
    ricevuti = []
    monkeypatch.setattr(
        dnd_fork.becmi_bestiario, "blocco_prompt",
        lambda livelli: ricevuti.append(list(livelli)) or "",
    )
    party = [_eroe("Vivo", 1), _eroe("Morto1", 1, True), _eroe("Morto2", 1, True)]
    avventura = {"titolo": "Prova", "stato_dungeon": {}}

    dnd_fork.costruisci_system_prompt(party, avventura)

    assert ricevuti == [[1]]


def test_bestiario_becmi_omesso_senza_eroi_vivi(monkeypatch):
    ricevuti = []
    monkeypatch.setattr(
        dnd_fork.becmi_bestiario, "blocco_prompt",
        lambda livelli: ricevuti.append(list(livelli)) or "BESTIARIO",
    )
    party = [_eroe("Morto", 3, True)]

    prompt = dnd_fork.costruisci_system_prompt(party, {"titolo": "Prova", "stato_dungeon": {}})

    assert ricevuti == []
    assert "BESTIARIO" not in prompt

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