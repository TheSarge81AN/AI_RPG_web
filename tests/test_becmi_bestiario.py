import os
import random
import unittest

from BECMI import becmi_bestiario as bestiario


def dati_disponibili():
    return os.path.isfile(bestiario.PERCORSO_DATI)


class BudgetTests(unittest.TestCase):
    def test_esempi_dello_srd(self):
        self.assertEqual(bestiario.budget_xp(1, 4, "low"), 200)
        self.assertEqual(bestiario.budget_xp(3, 5, "moderate"), 1125)
        self.assertEqual(bestiario.budget_xp(15, 6, "high"), 46800)

    def test_livelli_oltre_il_20_usano_la_riga_20(self):
        self.assertEqual(bestiario.budget_xp(36, 4, "high"), bestiario.budget_xp(20, 4, "high"))

    def test_alias_e_difficolta_non_valida(self):
        self.assertEqual(bestiario.budget_xp(5, 2, "alta"), bestiario.budget_xp(5, 2, "high"))
        with self.assertRaises(ValueError):
            bestiario.budget_xp(5, 2, "impossibile")

    def test_livello_medio_arrotonda_per_eccesso_a_meta(self):
        self.assertEqual(bestiario.livello_medio([3, 4]), 4)
        self.assertEqual(bestiario.livello_medio([]), 1)

    def test_party_vuoto_conta_almeno_un_personaggio(self):
        self.assertEqual(bestiario.budget_xp(1, 0, "low"), 50)


@unittest.skipUnless(dati_disponibili(), "dati/bestiario_srd521.json non presente")
class BestiarioDatiTests(unittest.TestCase):
    def test_creature_degli_esempi_srd(self):
        xp = {m["nome"]: m["xp"] for m in bestiario.carica_bestiario()}
        attesi = {"Bugbear Warrior": 200, "Giant Wasp": 100, "Giant Rat": 25, "Druid": 450, "Stirge": 25,
                  "Wight": 700, "Warhorse Skeleton": 100, "Skeleton": 50, "Adult Red Dragon": 18000,
                  "Fire Giant": 5000}
        for nome, valore in attesi.items():
            self.assertEqual(xp.get(nome), valore, nome)

    def test_sciami_normalizzati(self):
        sciami = [m for m in bestiario.carica_bestiario() if m["sciame"]]
        self.assertTrue(sciami)
        self.assertTrue(all(not m["tipo"].startswith("Swarm") for m in sciami))
        self.assertEqual({m["nome"]: m["tipo"] for m in sciami}["Swarm of Rats"], "Beast")

    def test_filtri(self):
        draghi = bestiario.elenca_mostri(tipi=["dragon"])
        self.assertTrue(draghi)
        self.assertTrue(all(m["tipo"] == "Dragon" for m in draghi))
        self.assertTrue(all(m["gs_valore"] <= 1 for m in bestiario.elenca_mostri(gs_max=1)))

    def test_scelta_entro_budget_e_riproducibile(self):
        for livello, n_pg, difficolta in [(1, 1, "low"), (3, 4, "moderate"), (9, 5, "high"), (20, 6, "high")]:
            incontro = bestiario.scegli_incontro(livello, n_pg, difficolta, rng=random.Random(11))
            self.assertLessEqual(incontro["xp_totale"], incontro["budget"])
            self.assertLessEqual(incontro["creature"], bestiario.max_creature(n_pg))
            self.assertEqual(incontro, bestiario.scegli_incontro(livello, n_pg, difficolta, rng=random.Random(11)))

    def test_scelta_per_tipo(self):
        incontro = bestiario.scegli_incontro(5, 4, "moderate", tipi=["Undead"], rng=random.Random(2))
        nomi = {m["nome"] for m in bestiario.elenca_mostri(tipi=["Undead"])}
        self.assertTrue(all(g["nome"] in nomi for g in incontro["gruppi"][:1]))

    def test_nessuna_creatura_adatta(self):
        with self.assertRaises(ValueError):
            bestiario.scegli_incontro(1, 1, "low", tipi=["Inesistente"])

    def test_blocco_prompt(self):
        blocco = bestiario.blocco_prompt([3, 3, 4, 4])
        self.assertIn("BESTIARIO BECMI", blocco)
        self.assertIn("1500 XP", blocco)
        self.assertIn("livello medio 4", blocco)
        self.assertIn("non riutilizzare i mostri del modulo", blocco)

    def test_dati_mancanti(self):
        with self.assertRaises(FileNotFoundError):
            bestiario.carica_bestiario(os.path.join("inesistente", "bestiario.json"))


if __name__ == "__main__":
    unittest.main()
