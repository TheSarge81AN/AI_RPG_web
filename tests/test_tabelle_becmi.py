from unittest.mock import patch

import dnd_fork as game
from BECMI import tabelle


def test_slot_per_classe_e_livello():
    slot = game.slot_incantesimi_per_cerchio
    assert slot("Chierico", 1) == {}
    assert slot("Chierico", 3) == slot("Elfo", 2) == slot("Mago", 2) == {1: 2}
    assert slot("Mago", 4) == {1: 2, 2: 2}
    assert slot("Mago", 10) == slot("Elfo", 10) == {1: 3, 2: 3, 3: 3, 4: 3, 5: 2}
    for classe, cerchi in (("Mago", 9), ("Chierico", 7)):
        precedenti = {}
        for livello in range(1, 37):
            attuali = slot(classe, livello)
            assert all(attuali[k] >= v for k, v in precedenti.items())
            precedenti = attuali
        assert precedenti == dict.fromkeys(range(1, cerchi + 1), 9)


def test_ladro_distingue_trovare_e_rimuovere_trappole():
    assert len(tabelle.LADRO) == 36
    abilita = game.calcola_slot_o_abilita("Ladro", 6)
    assert "Trovare trappole 35%" in abilita
    assert "Rimuovere trappole 34%" in abilita
    assert "Borseggio 195%" in game.calcola_slot_o_abilita("Ladro", 36)


def test_matrice_attacco():
    assert [tabelle.soglia_attacco(19, -ca)[0] for ca in range(7)] == [19, 20, 20, 20, 20, 20, 21]
    assert [tabelle.soglia_attacco(19, -ca)[0] for ca in range(14, 21)] == [29, 30, 30, 30, 30, 30, 31]
    assert "CA -5: 20+" in game.calcola_thac0_e_attacco("Guerriero", 1)[1]
    assert game.calcola_thac0_e_attacco("Mago", 36)[0] == 5
    assert game.calcola_thac0_e_attacco("Chierico", 36)[0] == 2
    assert game.calcola_thac0_e_attacco("Guerriero", 36)[0] == 1
    assert tabelle.soglia_attacco(-3, 9) == (1, 8)


def test_limite_individuale_di_avanzamento_tra_avventure():
    prima, seconda = {}, {}
    pg = dict(nome="Ada", classe="Guerriero", livello=1, costituzione=10,
              pe=8000, pf_max=8, pf_attuali=8)
    alleato = dict(pg, nome="Borin")
    with patch.object(game, "suona"), patch.object(game.random, "randint", return_value=4):
        assert len(game.verifica_livello_comando(pg, prima)) == 1
        assert game.verifica_livello_comando(pg, prima) == []
        assert (pg["livello"], pg["pf_max"], pg["pe"]) == (2, 12, 8000)
        assert len(game.verifica_livello_comando(alleato, prima)) == 1
        assert len(game.verifica_livello_comando(pg, seconda)) == 1
        assert pg["livello"] == 3
