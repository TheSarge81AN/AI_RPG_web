import unittest

from IRONSWORN.ironsworn_avventura import separa_attore
from web_py.web_actions import action_actor_override, parse_party_action_lines


class TestBecmiActorParsing(unittest.TestCase):
    party = ["Elara", "Elara la Rossa", "Dorian"]

    def test_prefisso_usa_il_nome_completo_e_conserva_il_testo(self):
        self.assertEqual(
            action_actor_override("elara la rossa:\ttorcia accesa", self.party, require_colon=True),
            ("Elara la Rossa", "torcia accesa"),
        )

    def test_con_selettore_un_nome_nel_testo_non_cambia_personaggio(self):
        action = "Elara mi accompagna."
        self.assertIsNone(action_actor_override(action, self.party, require_colon=True))
        self.assertEqual(action_actor_override(action, self.party), ("Elara", "mi accompagna."))

    def test_con_selettore_le_righe_senza_prefisso_sono_una_sola_azione(self):
        action = "Apro la porta.\nElara mi accompagna."
        self.assertIsNone(parse_party_action_lines(action, self.party, require_colon=True))

    def test_piu_personaggi_possono_agire_con_prefissi_espliciti(self):
        self.assertEqual(
            parse_party_action_lines(
                "Elara: apro la porta.\n\nDorian: resto in guardia.", self.party, require_colon=True
            ),
            [("Elara", "apro la porta."), ("Dorian", "resto in guardia.")],
        )

    def test_righe_con_e_senza_prefisso_non_vengono_attribuite_implicitamente(self):
        self.assertEqual(
            parse_party_action_lines("Elara: apro la porta.\nPoi entro.", self.party, require_colon=True),
            [],
        )


class TestIronswornActorParsing(unittest.TestCase):
    party = ["Aela", "Brenn"]

    def test_prefisso_esplicito_puo_indirizzare_un_comando(self):
        self.assertEqual(separa_attore("brenn: /scheda", self.party), ("Brenn", "/scheda"))

    def test_il_testo_senza_prefisso_resta_disponibile_per_il_selettore(self):
        action = "Apro la porta.\nBrenn mi segue."
        self.assertEqual(separa_attore(action, self.party), (None, action))
