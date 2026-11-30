import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ai_gate import (
    abilita_meccanica,
    costruisci_contesto_dadi,
    filtra_meccaniche,
    messaggio_fallback,
    nuova_scena,
)


def test_nessun_mostro_reazione_non_disponibile():
    scena = nuova_scena()
    assert not abilita_meccanica("reazione_mostri", scena)


def test_mostro_presente_ma_non_rilevato():
    scena = nuova_scena(
        mostri_presenti=["goblin"],
        incontro_attivo=True,
    )
    assert not abilita_meccanica("reazione_mostri", scena)


def test_reazione_disponibile_con_mostro_rilevato():
    scena = nuova_scena(
        mostri_presenti=["goblin"],
        mostri_rilevati=["goblin"],
        incontro_attivo=True,
    )
    assert abilita_meccanica("reazione_mostri", scena)


def test_reazione_non_ripetibile():
    scena = nuova_scena(
        mostri_rilevati=["goblin"],
        incontro_attivo=True,
        reazione_gia_risolta=True,
    )
    assert not abilita_meccanica("reazione_mostri", scena)


def test_morale_solo_in_combattimento():
    scena = nuova_scena(
        mostri_in_combattimento=["goblin"],
        morale_applicabile=True,
    )
    assert abilita_meccanica("morale_mostri", scena)


def test_attacco_solo_in_combattimento():
    scena = nuova_scena()
    assert not abilita_meccanica("attacco", scena)

    scena["combattimento_attivo"] = True
    assert abilita_meccanica("attacco", scena)


def test_filtra_richieste_non_autorizzate():
    scena = nuova_scena()
    richieste = [
        {"tipo": "reazione_mostri", "motivo": "potrebbero esserci mostri"},
        {"tipo": "attacco", "motivo": "tenta un colpo"},
    ]

    valide, rifiutate = filtra_meccaniche(richieste, scena)

    assert valide == []
    assert len(rifiutate) == 2


def test_contesto_dadi_esclude_meccaniche_irrilevanti():
    scena = nuova_scena()
    dadi = {
        "d6_espl": 3,
        "d6_inc": 2,
        "reazione_2d6": 8,
        "reazione_desc": "indecisi",
        "morale_2d6": 7,
        "d8": 5,
        "d6_a": 4,
        "d4": 2,
        "d20_dm": 12,
        "d100": 55,
    }

    contesto = costruisci_contesto_dadi(scena, dadi)

    assert contesto == ""
    assert "Reazione Mostri" not in contesto
    assert "Morale Mostri" not in contesto


def test_messaggio_fallback():
    messaggio = messaggio_fallback(
        [{"tipo": "reazione_mostri"}]
    )

    assert "reazione_mostri" in messaggio
    assert "Cosa fa il tuo personaggio?" in messaggio
