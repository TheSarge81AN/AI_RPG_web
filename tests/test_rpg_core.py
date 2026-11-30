import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rpg_core import (
    ALIAS_COMANDI,
    COMANDI,
    elenco_comandi,
    normalizza_testo,
    normalizza_titolo,
    risolvi_comando,
    risolvi_personaggio,
    valida_nuova_avventura,
    valida_risposta_ai,
)


@pytest.mark.parametrize(
    "ingresso,atteso",
    [
        ("Emanuele", "Emanuele"),
        ("  Emanuele  ", "Emanuele"),
        ("[Emanuele]", "Emanuele"),
        ("  [ Emanuele ]  ", "Emanuele"),
        ("[[Emanuele]]", "Emanuele"),
        ("Emanuele   Colo'", "Emanuele Colo'"),
        ("", ""),
        ("   ", ""),
        (None, ""),
    ],
)
def test_normalizza_testo(ingresso, atteso):
    assert normalizza_testo(ingresso) == atteso


def test_normalizza_testo_non_modifica_testo_valido():
    assert normalizza_testo("Valen di Corvobianco") == "Valen di Corvobianco"


def test_ogni_comando_canonico_esiste_negli_alias():
    for canonico in COMANDI:
        assert canonico in ALIAS_COMANDI
        assert ALIAS_COMANDI[canonico] == canonico


@pytest.mark.parametrize(
    "alias,canonico",
    [
        ("/inventario", "/inventario"),
        ("/zaino", "/inventario"),
        ("/equip", "/inventario"),
        ("/stato", "/stato"),
        ("/scheda", "/stato"),
        ("/status", "/stato"),
        ("/personaggi", "/personaggi"),
        ("/pg", "/personaggi"),
        ("/incantesimi", "/incantesimi"),
        ("/magie", "/incantesimi"),
        ("/aiuto", "/aiuto"),
        ("/help", "/aiuto"),
        ("/comandi", "/aiuto"),
    ],
)
def test_alias_comandi(alias, canonico):
    comando, argomento = risolvi_comando(alias)
    assert comando == canonico
    assert argomento == ""


@pytest.mark.parametrize(
    "testo,canonico,argomento",
    [
        ("/inventario", "/inventario", ""),
        ("/inventario Emanuele", "/inventario", "Emanuele"),
        ("/inventario [Emanuele]", "/inventario", "Emanuele"),
        ("/inventario   [ Emanuele ]  ", "/inventario", "Emanuele"),
        ("/zaino [Emanuele]", "/inventario", "Emanuele"),
        ("/equip Emanuele", "/inventario", "Emanuele"),
        ("/stato [Valen]", "/stato", "Valen"),
        ("/personaggio [Valen]", "/personaggio", "Valen"),
        ("/pg list", "/personaggi", "list"),
        ("/magie [Emanuele]", "/incantesimi", "Emanuele"),
    ],
)
def test_risolvi_comando_con_argomenti(testo, canonico, argomento):
    comando, risultato = risolvi_comando(testo)
    assert comando == canonico
    assert risultato == argomento


def test_comando_senza_prefisso_slash_non_e_un_comando():
    comando, argomento = risolvi_comando("guarda attorno")
    assert comando == ""
    assert argomento == "guarda attorno"


def test_comando_sconosciuto_viene_restuito_invariato():
    comando, argomento = risolvi_comando("/comando-inesistente valore")
    assert comando == "/comando-inesistente"
    assert argomento == "valore"


def test_comando_maiuscolo_e_normalizzato():
    comando, argomento = risolvi_comando("/INVENTARIO [EMANUELE]")
        assert comando == "/inventario"
    assert argomento == "EMANUELE"


def test_help_non_duplica_i_comandi():
    aiuto = elenco_comandi()

    for canonico in COMANDI:
        righe = [riga for riga in aiuto.splitlines() if riga.startswith(f"- `{canonico}`")]
        assert len(righe) == 1

    assert "/zaino" in aiuto
    assert "/equip" in aiuto
    assert "/scheda" in aiuto
    assert "/pg" in aiuto


@pytest.fixture
def personaggi():
    return {
        "Emanuele": {
            "nome": "Emanuele",
            "classe": "Guerriero",
            "pf_attuali": 10,
            "pf_max": 12,
        },
        "Valen": {
            "nome": "Valen",
            "classe": "Mago",
            "pf_attuali": 6,
            "pf_max": 6,
        },
    }


@pytest.mark.parametrize(
    "nome_richiesto",
    [
        "Emanuele",
        "  Emanuele  ",
        "[Emanuele]",
        "  [ Emanuele ]  ",
    ],
)
def test_risolvi_personaggio_con_formati_input(personaggi, nome_richiesto):
    pg, errore = risolvi_personaggio(nome_richiesto, personaggi)

    assert errore == ""
    assert pg is not None
    assert pg["nome"] == "Emanuele"


def test_risolvi_personaggio_case_insensitive(personaggi):
    pg, errore = risolvi_personaggio("EMANUELE", personaggi)

    assert errore == ""
    assert pg["nome"] == "Emanuele"


def test_risolvi_personaggio_attivo_quando_nome_assente(personaggi):
    pg, errore = risolvi_personaggio("", personaggi, "Valen")

    assert errore == ""
    assert pg["nome"] == "Valen"


def test_risolvi_personaggio_senza_attivo(personaggi):
    pg, errore = risolvi_personaggio("", personaggi)

    assert pg is None
    assert "Nessun personaggio attivo" in errore
    assert "/personaggi" in errore

def test_risolvi_personaggio_attivo_quando_nome_assente(personaggi):
    pg, errore = risolvi_personaggio("", personaggi, "Valen")

    assert errore == ""
    assert pg["nome"] == "Valen"


def test_risolvi_personaggio_senza_attivo(personaggi):
    pg, errore = risolvi_personaggio("", personaggi)

    assert pg is None
    assert "Nessun personaggio attivo" in errore
    assert "/personaggi" in errore



def test_risolvi_personaggio_non_trovato(personaggi):
    pg, errore = risolvi_personaggio("[Gandalf]", personaggi)

    assert pg is None
    assert "non trovato" in errore
    assert "Gandalf" in errore
    assert "Emanuele" in errore
    assert "Valen" in errore


def test_risolvi_personaggio_senza_personaggi():
    pg, errore = risolvi_personaggio("Emanuele", {})

    assert pg is None
    assert "non trovato" in errore
    assert "nessuno" in errore


@pytest.mark.parametrize(
    "input,atteso",
    [
        ("Avventura di Emanuele", "avventura-di-emanuele"),
        ("  AVVENTURA   DI  EMANUELE  ", "avventura-di-emanuele"),
        ("[Avventura di Emanuele]", "avventura-di-emanuele"),
        ("Avventura   di   Emanuele!", "avventura-di-emanuele"),
        ("", ""),
        ("   ", ""),
        (None, ""),
    ],
)
def test_normalizza_titolo(input, atteso):
    assert normalizza_titolo(input) == atteso


def test_avventura_duplicata_con_maiuscole_e_spazi():
    esistenti = [{"titolo": "Avventura di Emanuele"}]

    valida, errore = valida_nuova_avventura(
        "  AVVENTURA   DI  EMANUELE ",
        "Un inizio.",
        esistenti,
    )

    assert not valida
    assert "Esiste già" in errore
    assert "AVVENTURA DI EMANUELE" in errore


def test_avventura_duplicata_con_parentesi():
    esistenti = [{"titolo": "Avventura di Emanuele"}]

    valida, errore = valida_nuova_avventura(
        "[Avventura di Emanuele]",
        "Un inizio.",
        esistenti,
    )

    assert not valida


def test_avventura_duplicata_con_punteggiatura():
    esistenti = [{"titolo": "Avventura di Emanuele"}]

    valida, errore = valida_nuova_avventura(
        "Avventura   di   Emanuele!",
        "Un inizio.",
        esistenti,
    )

    assert not valida


def test_avventura_nuova_valida():
    esistenti = [{"titolo": "Altra avventura"}]

    valida, errore = valida_nuova_avventura(
        "Nuova avventura",
        "Un inizio.",
        esistenti,
    )

    assert valida
    assert errore == ""


def test_avventura_senza_titolo():
    valida, errore = valida_nuova_avventura("", "Un inizio.", [])

    assert not valida
    assert "titolo" in errore.lower()


def test_avventura_senza_titolo_ma_con_spazi():
    valida, errore = valida_nuova_avventura("   ", "Un inizio.", [])

    assert not valida
    assert "titolo" in errore.lower()


def test_avventura_senza_titolo():
    valida, errore = valida_nuova_avventura("", "Un inizio.", [])

    assert not valida
    assert "titolo" in errore.lower()


def test_avventura_senza_titolo_ma_con_spazi():
    valida, errore = valida_nuova_avventura("   ", "Un inizio.", [])

    assert not valida
    assert "titolo" in errore.lower()


def test_avventura_valida_con_lista_avventure_vuota():
    valida, errore = valida_nuova_avventura(
        "Nuova avventura",
        "Un inizio.",
        [],
    )

    assert valida
    assert errore == ""


def risposta_ai_valida():
    return {
        "narrazione": "La porta si apre su un corridoio buio.",
def test_avventura_valida_con_lista_avventure_vuota():
    valida, errore = valida_nuova_avventura(
        "Nuova avventura",
        "Un inizio.",
        [],
    )

    assert valida
    assert errore == ""


def risposta_ai_valida():
    return {
        "narrazione": "La porta si apre su un corridoio buio.",
        "azione_richiesta": "attendi_istruzioni",
        "meccaniche_richieste": [],
        "aggiornamenti_stato": {},
        "domanda_al_giocatore": "Cosa fai?",
    }


def test_risposta_ai_valida_completa():
    valida, errore = valida_risposta_ai(risposta_ai_valida())

    assert errore == ""
    assert valida is not None
    assert valida["narrazione"] == "La porta si apre su un corridoio buio."
    assert valida["azione_richiesta"] == "attendi_istruzioni"
    assert valida["meccaniche_richieste"] == []
    assert valida["aggiornamenti_stato"] == {}
    assert valida["domanda_al_giocatore"] == "Cosa fai?"


def test_risposta_ai_senza_domanda_usa_default():
    risposta = risposta_ai_valida()
    risposta.pop("domanda_al_giocatore")

    valida, errore = valida_risposta_ai(risposta)

    assert errore == ""
    assert valida["domanda_al_giocatore"] == "Cosa fai?"


def test_risposta_ai_senza_meccaniche_usa_lista_vuota():
    risposta = risposta_ai_valida()
    risposta.pop("meccaniche_richieste")

    valida, errore = valida_risposta_ai(risposta)

    assert errore == ""
    assert valida["meccaniche_richieste"] == []


def test_risposta_ai_senza_stato_usa_oggetto_vuoto():
    risposta = risposta_ai_valida()
    risposta.pop("aggiornamenti_stato")

    valida, errore = valida_risposta_ai(risposta)

    assert errore == ""
    assert valida["aggiornamenti_stato"] == {}


@pytest.mark.parametrize("campo", ["narrazione", "azione_richiesta"])
def test_risposta_ai_senza_campo_obbligatorio(campo):
    risposta = risposta_ai_valida()
    risposta.pop(campo)
    assert valida["aggiornamenti_stato"] == {}


@pytest.mark.parametrize("campo", ["narrazione", "azione_richiesta"])
def test_risposta_ai_senza_campo_obbligatorio(campo):
    risposta = risposta_ai_valida()
    risposta.pop(campo)

    valida, errore = valida_risposta_ai(risposta)

    assert valida is None
    assert campo in errore


def test_risposta_ai_non_dict():
    valida, errore = valida_risposta_ai("testo libero")

    valida, errore = valida_risposta_ai(risposta)
    assert valida is None
    assert "JSON" in errore

    assert valida is None
    assert campo in errore


def test_risposta_ai_non_dict():
    valida, errore = valida_risposta_ai("testo libero")

    assert valida is None
    assert "JSON" in errore


def test_risposta_ai_none():
    valida, errore = valida_risposta_ai(None)

    assert valida is None
    assert "JSON" in errore



def test_risposta_ai_none():
    valida, errore = valida_risposta_ai(None)

    assert valida is None
    assert "JSON" in errore


def test_risposta_ai_con_meccaniche_non_lista():
    risposta = risposta_ai_valida()
    risposta["meccaniche_richieste"] = "reazione_mostri"

    valida, errore = valida_risposta_ai(risposta)

    assert valida is None
    assert "lista" in errore


def test_risposta_ai_con_stato_non_dict():
    risposta = risposta_ai_valida()
    risposta["aggiornamenti_stato"] = ["mostri_rilevati"]

    valida, errore = valida_risposta_ai(risposta)

    assert valida is None
    assert "oggetto" in errore


def test_risposta_ai_con_meccaniche_valide():
    risposta = risposta_ai_valida()
    risposta["meccaniche_richieste"] = [
        {"tipo": "reazione_mostri", "motivo": "incontro attivo"}
    ]

    valida, errore = valida_risposta_ai(risposta)

    assert errore == ""
    assert valida["meccaniche_richieste"] == [
        {"tipo": "reazione_mostri", "motivo": "incontro attivo"}
    ]
