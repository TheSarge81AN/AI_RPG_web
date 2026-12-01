"""Test della morte esplicita di un personaggio Ironsworn."""

import pytest

from IRONSWORN import ironsworn_dati as dati
from IRONSWORN import ironsworn_mosse as mosse
from IRONSWORN import ironsworn_personaggio as pgmod
from IRONSWORN import ironsworn_sessione as sessione

def _personaggio(nome="Eirik"):
    asset = list(dati.elenca_asset().keys())[:3]
    return pgmod.crea_personaggio(
        nome,
        {
            "edge": 3,
            "heart": 2,
            "iron": 2,
            "shadow": 1,
            "wits": 1,
        },
        asset,
        "ironlander",
    )


def test_muori_segna_il_personaggio_come_morto():
    pg = _personaggio()
    pg["salute"] = 3
    pg["spirito"] = 4
    pg["scorte"] = 5

    risultato = mosse.muori(pg)

    assert pg["morto"] is True
    assert pg["salute"] == 0
    assert pg["spirito"] == 0
    assert pg["scorte"] == 0
    assert any("è morto" in effetto for effetto in risultato.effetti)
    assert "cimitero" in risultato.testo


def test_muori_su_personaggio_gia_morto_solleva_errore():
    pg = _personaggio()
    mosse.muori(pg)

    with pytest.raises(ValueError, match="già nel cimitero"):
        mosse.muori(pg)


def test_comando_morte_segna_il_personaggio_come_morto():
    pg = _personaggio()
    stato = sessione.nuovo_stato()
    sessione.aggiungi_personaggio(stato, pg)

    output = sessione.esegui_comando(stato, pg["nome"], "/morte")

    assert pg["morto"] is True
    assert pg["salute"] == 0
    assert pg["spirito"] == 0
    assert pg["scorte"] == 0
    assert "è morto" in output
    assert stato["registro"][-1]["attore"] == pg["nome"]


def test_comando_morte_su_personaggio_gia_morto_solleva_errore():
    pg = _personaggio()
    stato = sessione.nuovo_stato()
    sessione.aggiungi_personaggio(stato, pg)
    sessione.esegui_comando(stato, pg["nome"], "/morte")

    with pytest.raises(ValueError, match="già nel cimitero"):
        sessione.esegui_comando(stato, pg["nome"], "/morte")

