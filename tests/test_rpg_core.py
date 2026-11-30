import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rpg_core import (
    elenco_comandi,
    normalizza_testo,
    normalizza_titolo,
    risolvi_comando,
    risolvi_personaggio,
    valida_nuova_avventura,
    valida_risposta_ai,
)


def test_normalizza_parentesi_e_spazi():
    assert normalizza_testo("  [ Emanuele ]  ") == "Emanuele"
    assert normalizza_testo("/inventario   [Emanuele]") == "/inventario [Emanuele]"


def test_alias_inventario():
    for alias in ("/inventario", "/zaino", "/equip"):
        comando, argomento = risolvi_comando(f"{alias} [Emanuele]")
        assert comando == "/inventario"
        assert argomento == "Emanuele"


def test_alias_stato_e_personaggi():
    assert risolvi_comando("/scheda")[0] == "/stato"
    assert risolvi_comando("/status")[0] == "/stato"
    assert risolvi_comando("/pg")[0] == "/personaggi"
    assert risolvi_comando("/magie")[0] == "/incantesimi"


def test_help_compatto():
    aiuto = elenco_comandi()
    assert aiuto.count("/inventario") == 1
    assert "/zaino" in aiuto
    assert "/equip" in aiuto


def test_personaggio_con_parentesi():
    personaggi = {
        "Emanuele": {"nome": "Emanuele", "pf_attuali": 10},
        "Valen": {"nome": "Valen", "pf_attuali": 8},
    }

    pg, errore = risolvi_personaggio("[Emanuele]", personaggi)

    assert errore == ""
    assert pg["nome"] == "Emanuele"


def test_personaggio_non_trovato():
    personaggi = {"Valen": {"nome": "Valen"}}

    pg, errore = risolvi_personaggio("[Emanuele]", personaggi)

    assert pg is None
    assert "non trovato" in errore
    assert "Valen" in errore


def test_titolo_normalizzato():
    assert normalizza_titolo("  Avventura di Emanuele  ") == "avventura-di-emanuele"
    assert normalizza_titolo("AVVENTURA   DI  EMANUELE") == "avventura-di-emanuele"


def test_avventura_duplicata():
    esistenti = [{"titolo": "Avventura di Emanuele"}]

    valida, errore = valida_nuova_avventura(
        "  AVVENTURA   DI  EMANUELE ",
        "Un inizio.",
        esistenti,
    )

    assert not valida
    assert "Esiste già" in errore


def test_avventura_nuova_valida():
    esistenti = [{"titolo": "Altra avventura"}]

    valida, errore = valida_nuova_avventura(
        "Nuova avventura",
        "Un inizio.",
        esistenti,
    )

    assert valida
    assert errore == ""


def test_risposta_ai_valida():
    risposta = {
        "narrazione": "La porta si apre.",
        "azione_richiesta": "attendi_istruzioni",
        "meccaniche_richieste": [],
        "aggiornamenti_stato": {},
        "domanda_al_giocatore": "Cosa fai?",
    }

    valida, errore = valida_risposta_ai(risposta)

    assert valida is not None
    assert errore == ""


def test_risposta_ai_con_meccaniche_non_lista():
    risposta = {
        "narrazione": "La porta si apre.",
        "azione_richiesta": "attendi_istruzioni",
        "meccaniche_richieste": "reazione_mostri",
    }

    valida, errore = valida_risposta_ai(risposta)

    assert valida is None
    assert "lista" in errore
