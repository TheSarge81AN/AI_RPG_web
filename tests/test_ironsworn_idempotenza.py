"""Test di idempotenza e tiro in sospeso per il motore Ironsworn."""

from __future__ import annotations

import random
import unittest
from IRONSWORN import ironsworn_avventura as avventura
from IRONSWORN import ironsworn_dadi as dadi
from IRONSWORN import ironsworn_sessione as sessione

def personaggio(nome: str) -> dict:
    return {
        "nome": nome,
        "statistiche": {"edge": 2, "heart": 2, "iron": 2, "shadow": 2, "wits": 2},
        "indicatori": {"health": 5, "spirit": 5, "supply": 5},
        "slancio": 2,
        "impatti": {},
        "xp_guadagnata": 0,
        "xp_spesa": 0,
    }

class TestIdempotenzaIronsworn(unittest.TestCase):
    def setUp(self):
        self.avventura = {"stato_dungeon": {}}
        self.pg = personaggio("Aela")
        self.stato = avventura._stato_sessione(self.avventura, [self.pg])
        self.rng = random.Random(42)

    def test_giuramento_con_alias_non_crea_seconda_traccia(self):
        sessione.esegui_comando(self.stato, "Aela", "/voto formidabile Trovare la spada", self.rng)
        self.stato["tracce"][0]["chiave_voto"] = "aela|formidabile|trovare la spada"
        numero_tracce = len(self.stato["tracce"])

        esito = sessione.esegui_comando(
            self.stato,
            "Aela",
            "/giuramento spaventoso Trovare la spada",
            self.rng,
        )

        self.assertIn("Giuramento già fatto", esito)
        self.assertEqual(numero_tracce, len(self.stato["tracce"]))

    def test_completa_ripetuto_non_riesegue_il_tiro(self):
        sessione.esegui_comando(self.stato, "Aela", "/voto pericoloso Recuperare la reliquia", self.rng)
        traccia = self.stato["tracce"][0]
        traccia["tacche"] = 40

        primo = sessione.esegui_comando(
            self.stato,
            "Aela",
            '/completa "Recuperare la reliquia"',
            self.rng,
        )
        registro_dopo_primo = len(self.stato["registro"])
        evento = traccia.get("evento_completamento")

        secondo = sessione.esegui_comando(
            self.stato,
            "Aela",
            '/completa "Recuperare la reliquia"',
            self.rng,
        )

        self.assertIn("già stata completata", secondo)
        self.assertNotIn("già stata completata", primo)
        self.assertEqual(registro_dopo_primo, len(self.stato["registro"]))
        self.assertTrue(traccia["completata"])
        self.assertEqual(evento, traccia["evento_completamento"])

    def test_brucia_senza_tiro_in_sospeso_errore(self):
        with self.assertRaises(ValueError):
            sessione.esegui_comando(self.stato, "Aela", "/mossa brucia", self.rng)

    def test_tiro_azione_da_valori_non_tira_dado(self):
        esito = dadi.tiro_azione_da_valori(7, (5, 9), 10)

        self.assertEqual(esito.punteggio, 7)
        self.assertEqual(esito.sfida, (5, 9))
        self.assertEqual(esito.esito, dadi.COLPO_DEBOLE)
        self.assertTrue(esito.bruciabile)
        self.assertIsNone(esito.dado_azione)

if __name__ == "__main__":
    unittest.main()
