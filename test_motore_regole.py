"""Test deterministici per motore_regole.py.

Esecuzione:

    python -m unittest test_motore_regole.py
"""

import random
import unittest

from motore_regole import (
    StatoTiriSalvezzaMorte,
    abilita_ladro_basic_fantasy,
    applica_condizione,
    attacco_5e,
    danno_5e,
    iniziativa_5e,
    lancia_dadi,
    prova_abilita_5e,
    riposo_breve,
    riposo_lungo,
    rimuovi_condizione,
    salvezza_5e,
    sorpresa_iniziativa_basic_fantasy,
)


class TestMotoreRegole(unittest.TestCase):
    def test_lancia_dadi(self):
        rng = random.Random(42)
        esito = lancia_dadi("2d6+3", rng)

        self.assertEqual(len(esito.dadi), 2)
        self.assertEqual(esito.totale, sum(esito.dadi) + 3)
        self.assertTrue(all(1 <= dado <= 6 for dado in esito.dadi))

    def test_iniziativa_5e(self):
        rng = random.Random(42)
        partecipanti = [
            {"nome": "Eroe", "iniziativa": 2},
            {"nome": "Mostro", "iniziativa": 0},
        ]

        esiti = iniziativa_5e(partecipanti, rng)

        self.assertEqual(len(esiti), 2)
        self.assertIn(esiti[0]["nome"], {"Eroe", "Mostro"})
        self.assertGreaterEqual(esiti[0]["totale"], esiti[1]["totale"])

    def test_attacco_5e_critico_e_fallimento(self):
        rng = random.Random(1)
        critico = False
        fallimento = False

        for _ in range(500):
            esito = attacco_5e(5, 15, rng=rng)
            critico = critico or esito.metadati["critico"]
            fallimento = fallimento or esito.metadati["fallimento_critico"]

            if esito.metadati["critico"]:
                self.assertTrue(esito.successo)
            if esito.metadati["fallimento_critico"]:
                self.assertFalse(esito.successo)

        self.assertTrue(critico)
        self.assertTrue(fallimento)

    def test_danno_5e_resistenze(self):
        rng = random.Random(42)
        esito = danno_5e(
            "4d6+2",
            tipo_danno="fuoco",
            resistenze=("fuoco",),
            rng=rng,
        )

        self.assertEqual(esito.totale, esito.metadati["danno_base"] // 2)

    def test_salvezza_e_abilita(self):
        rng = random.Random(42)
        salvezza = salvezza_5e(3, 12, rng=rng)
        abilita = prova_abilita_5e(2, 10, rng=rng)

        self.assertEqual(salvezza.successo, salvezza.totale >= 12)
        self.assertEqual(abilita.successo, abilita.totale >= 10)

    def test_tiri_salvezza_morte(self):
        rng = random.Random(42)
        stato = StatoTiriSalvezzaMorte()

        for _ in range(20):
            if stato.morto or stato.rialzato:
                break
            stato.tiro_salvezza_morte(rng)

        self.assertTrue(stato.morto or stato.rialzato or stato.stabile)

    def test_condizioni(self):
        stato = {"condizioni": []}
        stato = applica_condizione(stato, "prono")
        self.assertIn("prono", stato["condizioni"])

        stato = rimuovi_condizione(stato, "prono")
        self.assertNotIn("prono", stato["condizioni"])

    def test_riposo_breve_e_lungo(self):
        rng = random.Random(42)
        personaggio = {
            "pf": 10,
            "pf_massimi": 30,
            "dadi_vita": 4,
            "dadi_per_livello": "1d8",
            "modificatore_costituzione": 2,
            "livello": 4,
        }

        aggiornato, esito = riposo_breve(personaggio, 2, rng)
        self.assertGreater(aggiornato["pf"], 10)
        self.assertEqual(aggiornato["dadi_vita"], 2)

        aggiornato, esito = riposo_lungo(aggiornato)
        self.assertEqual(aggiornato["pf"], 30)
        self.assertEqual(aggiornato["dadi_vita"], 4)

    def test_regole_basic_fantasy_homebrew(self):
        rng = random.Random(42)
        esito = abilita_ladro_basic_fantasy(50, rng)
        self.assertEqual(esito.successo, esito.totale <= 50)

        risultato = sorpresa_iniziativa_basic_fantasy(rng)
        self.assertIn(risultato["iniziativa"]["prima_mossa"], {"eroi", "nemici", "simultanea"})


if __name__ == "__main__":
    unittest.main()
