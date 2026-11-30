import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ai_gate import (
    PROMPT_DM,
    abilita_meccanica,
    costruisci_contesto_dadi,
    filtra_meccaniche,
    messaggio_fallback,
    nuova_scena,
)


def test_scena_predefinita():
    scena = nuova_scena()
    assert not abilita_meccanica("reazione_mostri", scena)

    assert scena["mostri_presenti"] == []
    assert scena["mostri_rilevati"] == []
    assert scena["incontro_attivo"] is False
    assert scena["incontro_possibile"] is False
    assert scena["combattimento_attivo"] is False
    assert scena["esplorazione_attiva"] is False
    assert scena["morale_applicabile"] is False
    assert scena["reazione_gia_risolta"] is False
    assert scena["incantesimo_selezionato"] is None


def test_scena_con_override():
    scena = nuova_scena(
        luogo="Corridoio",
        illuminazione="torcia",
        mostri_presenti=["goblin"],
        incontro_attivo=True,
    )
    assert not abilita_meccanica("reazione_mostri", scena)

    assert scena["luogo"] == "Corridoio"
    assert scena["illuminazione"] == "torcia"
    assert scena["mostri_presenti"] == ["goblin"]
    assert scena["mostri_rilevati"] == []


@pytest.mark.parametrize(
    "tipo,atteso",
    [
        ("esplorazione", False),
        ("incontro", False),
        ("reazione_mostri", False),
        ("morale_mostri", False),
        ("attacco", False),
        ("danno", False),
        ("incantesimo", False),
        ("meccanica_sconosciuta", False),
        ("", False),
    ],
    )
def test_meccaniche_non_disponibili_nella_scena_base(tipo, atteso):
    assert abilita_meccanica(tipo, nuova_scena()) is atteso


def test_esplorazione_disponibile():
    scena = nuova_scena(esplorazione_attiva=True)
    assert abilita_meccanica("esplorazione", scena)


def test_incontro_possibile_disponibile():
    scena = nuova_scena(incontro_possibile=True)
    assert abilita_meccanica("incontro", scena)


def test_reazione_richiede_mostro_rilevato_e_incontro():
    scena = nuova_scena(mostri_rilevati=["goblin"])
    assert not abilita_meccanica("reazione_mostri", scena)

    scena["incontro_attivo"] = True
    assert abilita_meccanica("reazione_mostri", scena)


def test_reazione_non_ripetibile():
    scena = nuova_scena(
        mostri_rilevati=["goblin"],
        incontro_attivo=True,
        reazione_gia_risolta=True,
    )

    assert not abilita_meccanica("reazione_mostri", scena)


def test_morale_richiede_combattimento_e_applicabilita():
    scena = nuova_scena(mostri_in_combattimento=["goblin"])
    assert not abilita_meccanica("morale_mostri", scena)

    scena["morale_applicabile"] = True
    assert abilita_meccanica("morale_mostri", scena)


def test_attacco_e_danno_richiedono_combattimento():
    scena = nuova_scena()
    assert not abilita_meccanica("attacco", scena)
    assert not abilita_meccanica("danno", scena)

    scena["combattimento_attivo"] = True
    assert abilita_meccanica("attacco", scena)
    assert abilita_meccanica("danno", scena)


def test_incantesimo_richiede_selezione():
    scena = nuova_scena()
    assert not abilita_meccanica("incantesimo", scena)

    scena["incantesimo_selezionato"] = "Dardo incantato"
    assert abilita_meccanica("incantesimo", scena)


def test_tipo_meccanica_case_insensitive():
    scena = nuova_scena(combattimento_attivo=True)
    assert abilita_meccanica("ATTACCO", scena)
    assert abilita_meccanica(" Attacco ", scena)


def test_filtra_meccaniche_valide_e_rifiutate():
    scena = nuova_scena(
        mostri_rilevati=["goblin"],
        incontro_attivo=True,
        combattimento_attivo=True,
    )

    richieste = [
        {"tipo": "reazione_mostri", "motivo": "incontro attivo"},
        {"tipo": "attacco", "motivo": "combattimento attivo"},
        {"tipo": "morale_mostri", "motivo": "non applicabile"},
    ]

    valide, rifiutate = filtra_meccaniche(richieste, scena)

    assert [item["tipo"] for item in valide] == ["reazione_mostri", "attacco"]
    assert [item["tipo"] for item in rifiutate] == ["morale_mostri"]


def test_filtra_meccaniche_con_input_vuoto():
    valide, rifiutate = filtra_meccaniche(None, nuova_scena())

    assert valide == []
    assert rifiutate == []


def test_filtra_meccaniche_normalizza_tipo():
    scena = nuova_scena(combattimento_attivo=True)
    valide, rifiutate = filtra_meccaniche(
        [{"tipo": " ATTACCO "}],
        scena,
    )

    assert len(valide) == 1
    assert rifiutate == []

    assert len(valide) == 1
    assert rifiutate == []

def test_contesto_dadi_vuoto_nella_scena_base():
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

    assert costruisci_contesto_dadi(nuova_scena(), dadi) == ""


def test_contesto_dadi_esplorazione():
    scena = nuova_scena(esplorazione_attiva=True)
    contesto = costruisci_contesto_dadi(scena, {"d6_espl": 4})

    assert contesto == "Esplorazione 1d6: 4"


def test_contesto_dadi_incontro():
    scena = nuova_scena(incontro_possibile=True)
    contesto = costruisci_contesto_dadi(scena, {"d6_inc": 2})

    assert contesto == "Incontro 1d6: 2"


def test_contesto_dadi_reazione():
    scena = nuova_scena(
        mostri_rilevati=["goblin"],
        incontro_attivo=True,
    )
    contesto = costruisci_contesto_dadi(
        scena,
        {"reazione_2d6": 8, "reazione_desc": "indecisi"},
    )

    assert contesto == "Reazione Mostri 2d6: 8 (indecisi)"


def test_contesto_dadi_morale():
    scena = nuova_scena(
        mostri_in_combattimento=["goblin"],
        morale_applicabile=True,
    )
    contesto = costruisci_contesto_dadi(scena, {"morale_2d6": 7})

    assert contesto == "Morale Mostri 2d6: 7"


def test_contesto_dadi_combattimento():
    scena = nuova_scena(combattimento_attivo=True)
    contesto = costruisci_contesto_dadi(
        scena,
        {
            "d8": 5,
            "d6_a": 4,
            "d4": 2,
            "d20_dm": 12,
            "d100": 55,
        },
    )

    assert contesto == "Danni 1d8: 5, 1d6: 4, 1d4: 2 | DM 1d20: 12 | d%: 55"


def test_contesto_dadi_combina_meccaniche_disponibili():
    scena = nuova_scena(
        esplorazione_attiva=True,
        incontro_possibile=True,
        mostri_rilevati=["goblin"],
        incontro_attivo=True,
    )

    contesto = costruisci_contesto_dadi(
        scena,
        {
            "d6_espl": 3,
            "d6_inc": 2,
            "reazione_2d6": 8,
            "reazione_desc": "indecisi",
        },
    )

    assert "Esplorazione 1d6: 3" in contesto
    assert "Incontro 1d6: 2" in contesto
    assert "Reazione Mostri 2d6: 8 (indecisi)" in contesto
    assert "Morale Mostri" not in contesto
    assert "Danni 1d8" not in contesto


def test_messaggio_fallback_vuoto():
    assert messaggio_fallback([]) == ""


def test_messaggio_fallback_con_richieste():
    messaggio = messaggio_fallback(
        [
            {"tipo": "reazione_mostri"},
            {"tipo": "attacco"},
        ]
    )

    assert "reazione_mostri" in messaggio
    assert "attacco" in messaggio
    assert "Cosa fa il tuo personaggio?" in messaggio


def test_prompt_dm_vieta_azioni_proattive():
    assert "NON agire al posto del giocatore" in PROMPT_DM
    assert "NON eseguire tiri" in PROMPT_DM
    assert "meccaniche_disponibili" in PROMPT_DM
    assert "Termina ogni risposta" in PROMPT_DM
