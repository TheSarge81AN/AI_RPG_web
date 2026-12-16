import random
import unittest

from IRONSWORN import ironsworn_fork as iw


class IronswornForkTests(unittest.TestCase):
    def test_valuta(self):
        self.assertEqual(iw.valuta(8, (3, 7)), iw.COLPO_FORTE)
        self.assertEqual(iw.valuta(5, (3, 7)), iw.COLPO_DEBOLE)
        self.assertEqual(iw.valuta(3, (3, 7)), iw.FALLIMENTO)

    def test_punteggio_limitato_a_10(self):
        esito = iw.tiro_azione(5, bonus=5, rng=random.Random(1))
        self.assertLessEqual(esito.punteggio, 10)

    def test_progresso(self):
        esito = iw.tiro_progresso(40, rng=random.Random(2))
        self.assertEqual(esito.punteggio, 10)
        self.assertIsNone(esito.dado_azione)

    def test_slancio(self):
        self.assertEqual(iw.limita_slancio(99), iw.SLANCIO_MAX)
        self.assertEqual(iw.limita_slancio(-99), iw.SLANCIO_MIN)

    def test_elenca_moduli_per_motore(self):
        import os, tempfile
        with tempfile.TemporaryDirectory() as tmp:
            cartella = os.path.join(tmp, "mod")
            os.makedirs(cartella)
            for nome in ("b.pdf", "a.PDF", "x.txt"):
                open(os.path.join(cartella, nome), "w").close()
            iw.CARTELLE_MODULI["prova"] = cartella
            try:
                self.assertEqual(iw.elenca_moduli("prova"), ["a.PDF", "b.pdf"])
            finally:
                del iw.CARTELLE_MODULI["prova"]

    def test_datasworn_e_info_motori(self):
        self.assertEqual(iw.carica_datasworn("classic")["_id"], "classic")
        with self.assertRaises(ValueError):
            iw.carica_datasworn("inesistente")
        self.assertEqual(set(iw.INFO_MOTORI), set(iw.MOTORI))


if __name__ == "__main__":
    unittest.main()

