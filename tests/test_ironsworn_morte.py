"""Test della morte esplicita di un personaggio Ironsworn."""

import pytest
import random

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
    pg["indicatori"]["health"] = 3
    pg["indicatori"]["spirit"] = 4
    pg["indicatori"]["supply"] = 5

    risultato = mosse.muori(pg)

    assert pg["morto"] is True
    assert pg["indicatori"]["health"] == 0
    assert pg["indicatori"]["spirit"] == 0
    assert pg["indicatori"]["supply"] == 0
    assert any("morto" in effetto for effetto in risultato.effetti)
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
    assert pg["indicatori"]["health"] == 0
    assert pg["indicatori"]["spirit"] == 0
    assert pg["indicatori"]["supply"] == 0
    assert "è morto" in output
    assert stato["registro"][-1]["attore"] == pg["nome"]


def test_comando_morte_su_personaggio_gia_morto_solleva_errore():
    pg = _personaggio()
    stato = sessione.nuovo_stato()
    sessione.aggiungi_personaggio(stato, pg)
    sessione.esegui_comando(stato, pg["nome"], "/morte")

    with pytest.raises(ValueError, match="già nel cimitero"):
        sessione.esegui_comando(stato, pg["nome"], "/morte")

def test_salute_zero_non_uccide_automaticamente():
    pg = _personaggio()
    pg["indicatori"]["health"] = 0

    risultato = mosse.risolvi_azione(pg, "face_danger", "iron", 0, False)

    assert not pg.get("morto")
    assert "cimitero" not in risultato.testo

def test_endure_harm_riduce_salute():
    pg = _personaggio()
    pg["indicatori"]["health"] = 5
    mosse.risolvi_endure_harm(pg, 2, scelta_forte="slancio", rng=random.Random(1))
    assert pg["indicatori"]["health"] == 3


def test_endure_harm_a_zero_non_uccide():
    pg = _personaggio()
    pg["indicatori"]["health"] = 0
    mosse.risolvi_endure_harm(pg, 2, su_zero="tabella", rng=random.Random(1))
    assert not pg.get("morto")

def test_conseguenza_a_zero_segna_ferito_come_impatto():
    pg = _personaggio()
    risultato = mosse.RisultatoMossa("suffer/endure_harm", "Endure Harm")

    mosse._conseguenza_a_zero(pg, risultato, "ferito", random.Random(1))

    assert pg["impatti"]["wounded"] is True
    assert pgmod.slancio_max(pg) == 9


def test_conseguenza_a_zero_con_ferito_gia_segnato_usa_mutilato():
    pg = _personaggio()
    pgmod.imposta_impatto(pg, "wounded", True)
    risultato = mosse.RisultatoMossa("suffer/endure_harm", "Endure Harm")

    mosse._conseguenza_a_zero(pg, risultato, "ferito", random.Random(1))

    assert pg["impatti"]["maimed"] is True
    assert any("era già segnato" in nota for nota in risultato.note)