import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from session_engine import (
    applica_azione,
    elabora_risposta_ai,
    meccaniche_disponibili,
    nuova_sessione,
    opzioni_disponibili,
    riepilogo_sessione,
    valida_azione,
)


@pytest.fixture
def personaggio():
    return {
        "nome": "Emanuele",
        "classe": "Guerriero",
        "livello": 1,
        "pf_attuali": 10,
        "pf_max": 12,
        "equip": ["Spada lunga"],
        "incantesimi_memorizzati": [],
        "slot_usati": {},
    }


def test_sessione_base(personaggio):
    sessione = nuova_sessione(personaggio)

    assert sessione["personaggio"]["nome"] == "Emanuele"
    assert sessione["scena"]["combattimento_attivo"] is False
    assert sessione["turno"] == 0
    assert "attendi" in opzioni_disponibili(sessione)
    assert "attacca" not in opzioni_disponibili(sessione)


def test_meccaniche_disponibili_nella_scena_base(personaggio):
    sessione = nuova_sessione(personaggio)

    assert meccaniche_disponibili(sessione) == []


def test_attacco_non_disponibile_fuori_combattimento(personaggio):
    sessione = nuova_sessione(personaggio)

    valida, errore = valida_azione("attacca", sessione)

    assert not valida
    assert "non è disponibile" in errore


def test_attacco_disponibile_in_combattimento(personaggio):
    sessione = nuova_sessione(
        personaggio,
        {"combattimento_attivo": True},
    )

    valida, errore = valida_azione("attacca", sessione)

    assert valida
    assert errore == ""


def test_avanza_disponibile_in_esplorazione(personaggio):
    sessione = nuova_sessione(
        personaggio,
        {"esplorazione_attiva": True},
    )

    valida, errore = valida_azione("avanza", sessione)

    assert valida
    assert errore == ""


def test_azione_vuota_non_valida(personaggio):
    sessione = nuova_sessione(personaggio)

    valida, errore = valida_azione("", sessione)

    assert not valida
    assert "Dichiara un'azione" in errore


def test_applica_azione_incrementa_turno(personaggio):
    sessione = nuova_sessione(personaggio)

    applica_azione(sessione, "esamina")

    assert sessione["turno"] == 1
    assert sessione["ultimo_azione"] == "esamina"
    assert sessione["scena"]["ultimo_evento"] == "esamina"


def test_applica_azione_non_valida_non_incrementa_turno(personaggio):
    sessione = nuova_sessione(personaggio)

    applica_azione(sessione, "attacca")

    assert sessione["turno"] == 0
    assert sessione["ultimo_azione"] == ""


def test_risposta_ai_valida_aggiorna_stato(personaggio):
    sessione = nuova_sessione(personaggio)
    risposta = {
        "narrazione": "La porta si apre su un corridoio buio.",
        "azione_richiesta": "attendi_istruzioni",
        "meccaniche_richieste": [],
        "aggiornamenti_stato": {
            "luogo": "Corridoio",
            "esplorazione_attiva": True,
        },
        "domanda_al_giocatore": "Cosa fai?",
    }

    pulita, rifiutate, errore = elabora_risposta_ai(sessione, risposta)

    assert errore == ""
    assert pulita is not None
    assert sessione["scena"]["luogo"] == "Corridoio"
    assert sessione["scena"]["esplorazione_attiva"] is True
    assert "avanza" in opzioni_disponibili(sessione)
    assert rifiutate == []


def test_risposta_ai_con_meccanica_non_autorizzata(personaggio):
    sessione = nuova_sessione(personaggio)
    risposta = {
        "narrazione": "Senti un rumore sospetto.",
        "azione_richiesta": "attendi_istruzioni",
        "meccaniche_richieste": [
            {"tipo": "reazione_mostri", "motivo": "potrebbero esserci mostri"}
        ],
        "aggiornamenti_stato": {},
        "domanda_al_giocatore": "Cosa fai?",
    }

    pulita, rifiutate, errore = elabora_risposta_ai(sessione, risposta)

    assert errore == ""
    assert pulita["meccaniche_richieste"] == []
    assert len(rifiutate) == 1
    assert rifiutate[0]["tipo"] == "reazione_mostri"


def test_risposta_ai_non_valida_non_aggiorna_stato(personaggio):
    sessione = nuova_sessione(personaggio)

    pulita, rifiutate, errore = elabora_risposta_ai(sessione, "testo libero")

    assert pulita is None
    assert rifiutate == []
    assert "JSON" in errore
    assert sessione["scena"]["luogo"] == ""


def test_riepilogo_sessione(personaggio):
    sessione = nuova_sessione(
        personaggio,
        {"combattimento_attivo": True},
    )

    riepilogo = riepilogo_sessione(sessione)

    assert riepilogo["personaggio"]["nome"] == "Emanuele"
    assert riepilogo["scena"]["combattimento_attivo"] is True
    assert "attacco" in riepilogo["meccaniche_disponibili"]
    assert "attacca" in riepilogo["opzioni_disponibili"]
