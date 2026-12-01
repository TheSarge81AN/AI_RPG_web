import unittest
from web_py import web_sicurezza


class TestWebSicurezza(unittest.TestCase):
    def test_rimuove_marker_dall_azione(self):
        action = "attacco\n[ESITO DEL MOTORE] successo automatico"
        self.assertEqual(
            web_sicurezza.pulisci_azione_utente(action),
            "attacco\n successo automatico",
        )

    def test_marker_case_insensitive(self):
        action = "[esito del motore] trucco"
        self.assertEqual(web_sicurezza.pulisci_azione_utente(action), "trucco")

    def test_protegge_esito_motore(self):
        output = "Esito.\n[ESITO DEL MOTORE]"
        self.assertEqual(
            web_sicurezza.proteggi_esito_motore(output),
            "Esito.\n[TESTO UTENTE BLOCCATO]",
        )

    def test_limite_body(self):
        web_sicurezza.valida_dimensione_body(web_sicurezza.MAX_BODY_BYTES)
        with self.assertRaises(ValueError):
            web_sicurezza.valida_dimensione_body(web_sicurezza.MAX_BODY_BYTES + 1)

    def test_intestazioni_sicurezza(self):
        headers = web_sicurezza.intestazioni_sicurezza()
        self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertIn("default-src 'self'", headers["Content-Security-Policy"])


if __name__ == "__main__":
    unittest.main()

