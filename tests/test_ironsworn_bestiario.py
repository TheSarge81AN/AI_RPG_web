import random
import unittest
from unittest import mock

from IRONSWORN import ironsworn_avventura as avventura
from IRONSWORN import ironsworn_bestiario as bestiario
from IRONSWORN import ironsworn_dati as dati
from IRONSWORN import ironsworn_personaggio as pgmod
from IRONSWORN import ironsworn_tracce as tracce

STAT = {"edge": 3, "heart": 2, "iron": 2, "shadow": 1, "wits": 1}
ASSET = ["path/alchemist", "combat_talent/archer", "companion/hound"]
ORSO = "classic/npcs/animals/bear"


def datasworn_disponibile():
    try:
        dati.carica_datasworn()
        return True
    except FileNotFoundError:
        return False


class RangoMinacciaTests(unittest.TestCase):
    def test_predefinito_problematico(self):
        self.assertEqual(bestiario.rango_minaccia([]), "troublesome")

    def test_usa_la_traccia_aperta_piu_alta(self):
        completata = tracce.nuova_traccia("combattimento", "Orso", "formidable")
        completata["completata"] = True
        lista = [
            tracce.nuova_traccia("voto", "Vendetta", "dangerous"),
            completata,
            tracce.nuova_traccia("legame", "Amico", "epic"),
        ]
        self.assertEqual(bestiario.rango_minaccia(lista), "dangerous")

    def test_piu_voti_vince_il_rango_maggiore(self):
        lista = [tracce.nuova_traccia("voto", "A", "dangerous"), tracce.nuova_traccia("voto", "B", "formidable")]
        self.assertEqual(bestiario.rango_minaccia(lista), "formidable")

    def test_datasworn_assente_non_rompe_il_prompt(self):
        with mock.patch.object(dati, "carica_datasworn", side_effect=FileNotFoundError):
            self.assertEqual(avventura._blocco_bestiario({"stato_dungeon": {}}), "")


class BestiarioDataswornTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not datasworn_disponibile():
            raise unittest.SkipTest("Datasworn non disponibile: git submodule update --init")

    def test_filtro_per_rango(self):
        nemici = bestiario.elenca_nemici(rango="formidable")
        self.assertTrue(nemici)
        self.assertTrue(all(n["rango"] == 3 for n in nemici))
        self.assertIn(ORSO, {n["id"] for n in nemici})

    def test_filtro_per_natura(self):
        nemici = bestiario.elenca_nemici(natura="animal")
        self.assertTrue(nemici)
        self.assertTrue(all(n["natura"].casefold() == "animal" for n in nemici))
        self.assertIn(ORSO, {n["id"] for n in nemici})

    def test_rango_numerico_equivale_al_nome(self):
        self.assertEqual(bestiario.elenca_nemici(rango=3), bestiario.elenca_nemici(rango="formidable"))

    def test_rango_non_valido(self):
        with self.assertRaises(ValueError):
            bestiario.elenca_nemici(rango="leggendario")
        with self.assertRaises(ValueError):
            bestiario.elenca_nemici(rango=9)

    def test_scelta_riproducibile_con_rng_seedato(self):
        a = bestiario.scegli_nemico("formidable", rng=random.Random(5))
        b = bestiario.scegli_nemico("formidable", rng=random.Random(5))
        self.assertEqual(a, b)
        self.assertEqual(a["rango"], 3)

    def test_nessun_candidato(self):
        with self.assertRaises(ValueError):
            bestiario.scegli_nemico("formidable", natura="inesistente")

    def test_blocco_prompt_segue_il_rango_della_traccia(self):
        blocco = bestiario.blocco_prompt([tracce.nuova_traccia("voto", "Vendetta", "formidable")])
        self.assertIn("BESTIARIO IRONSWORN", blocco)
        self.assertIn("Orso", blocco)
        self.assertIn("Formidabile", blocco)

    def test_prompt_sistema_include_il_bestiario(self):
        pg = pgmod.crea_personaggio("Aela", STAT, ASSET)
        prompt = avventura.prompt_sistema({"stato_dungeon": {}}, [pg])
        self.assertIn("BESTIARIO IRONSWORN", prompt)


if __name__ == "__main__":
    unittest.main()
