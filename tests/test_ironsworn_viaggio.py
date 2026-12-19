import random
import unittest

from IRONSWORN import ironsworn_dadi as dadi
from IRONSWORN import ironsworn_personaggio as pgmod
from IRONSWORN import ironsworn_sessione as sessione
from IRONSWORN import ironsworn_tracce as tracce

STAT = {"edge": 3, "heart": 2, "iron": 2, "shadow": 1, "wits": 1}
ASSET = ["path/alchemist", "combat_talent/archer", "companion/hound"]


class FakeRng(random.Random):
    def __init__(self, *valori: int):
        super().__init__(0)
        self.valori = list(valori)

    def randint(self, a: int, b: int) -> int:
        return self.valori.pop(0)


class NuovoViaggioTests(unittest.TestCase):
    def setUp(self):
        self.stato = sessione.nuovo_stato()
        self.pg = pgmod.crea_personaggio("Aela", STAT, ASSET)
        sessione.aggiungi_personaggio(self.stato, self.pg)

    def tira(self, comando, *dadi_):
        return sessione.esegui_comando(self.stato, "Aela", comando, FakeRng(*dadi_))

    def scegli(self, opzione, *dadi_, testo=""):
        attesa = sessione.scelta_mossa_in_attesa(self.stato, "Aela")
        comando = sessione.comando_scelta_mossa(attesa)
        argomento = f' "{testo}"' if testo else ""
        return sessione.esegui_comando(
            self.stato, "Aela", f"/{comando} {opzione} {attesa['id']}{argomento}", FakeRng(*dadi_),
        )

    def apri_viaggio(self, *dadi):
        self.tira("/mossa Intraprendi un Viaggio", 3, 1, 8)
        return self.scegli("nuovo", *dadi, testo="Bosco Grigio")

    def test_nuovo_viaggio_tira_il_rango_e_segna_la_prima_tappa(self):
        supply = self.pg["indicatori"]["supply"]
        riepilogo = self.apri_viaggio(47)
        self.assertIn("Pericoloso (d100 47)", riepilogo)
        self.assertEqual(self.stato["tracce"], [])
        self.scegli("conferma")
        (viaggio,) = self.stato["tracce"]
        self.assertEqual((viaggio["nome"], viaggio["rango"], viaggio["tacche"]), ("Bosco Grigio", "dangerous", 8))
        self.assertEqual(self.pg["indicatori"]["supply"], supply - 1)
        self.assertIsNone(sessione.scelta_mossa_in_attesa(self.stato, "Aela"))

    def test_rango_proposto_resta_lo_stesso_alla_riapertura(self):
        riepilogo = self.apri_viaggio(47)
        self.assertEqual(self.tira("/sceltamossa"), sessione.scelta_mossa_in_attesa(self.stato, "Aela")["riepilogo"])
        self.assertIn("Pericoloso (d100 47)", riepilogo)
        self.assertEqual(self.stato["tracce"], [])

    def test_nome_vuoto_usa_la_destinazione_prevista(self):
        self.stato["viaggio_previsto"] = {"nuovo": True, "destinazione": "Cima Spezzata"}
        self.tira("/mossa Intraprendi un Viaggio", 3, 1, 8)
        voci = {voce.chiave: voce.etichetta for voce in sessione.scelte.opzioni(
            self.stato, self.pg, sessione.scelta_mossa_in_attesa(self.stato, "Aela"))}
        self.assertIn("Cima Spezzata", voci["nuovo"])
        self.scegli("nuovo", 91)
        self.scegli("conferma")
        self.assertEqual((self.stato["tracce"][0]["nome"], self.stato["tracce"][0]["rango"]), ("Cima Spezzata", "extreme"))
        self.assertNotIn("viaggio_previsto", self.stato)

    def test_nome_mancante_non_consuma_dadi_ne_suggerimento(self):
        self.tira("/mossa Intraprendi un Viaggio", 3, 1, 8)
        with self.assertRaisesRegex(ValueError, "nome del viaggio"):
            self.scegli("nuovo", 10)
        self.assertEqual(sessione.scelta_mossa_in_attesa(self.stato, "Aela")["fase"], "tappa")

    def test_dado_manuale_mancante_lascia_intatta_la_scelta(self):
        self.tira("/mossa Intraprendi un Viaggio", 3, 1, 8)
        attesa = sessione.scelta_mossa_in_attesa(self.stato, "Aela")
        with self.assertRaises(dadi.DadiRichiesti) as errore:
            sessione.esegui_comando(
                self.stato, "Aela", f'/sceltamossa nuovo {attesa["id"]} "Bosco Grigio"', dadi.DadiManuali([]),
            )
        self.assertEqual(errore.exception.facce, (100,))
        self.assertEqual((attesa["fase"], self.stato["tracce"]), ("tappa", []))

    def test_viaggio_gia_aperto_con_lo_stesso_nome_non_si_duplica(self):
        self.apri_viaggio(47)
        esistente = tracce.nuova_traccia("viaggio", "bosco grigio", "formidable")
        self.stato["tracce"].append(esistente)
        self.scegli("conferma")
        self.assertEqual((len(self.stato["tracce"]), esistente["tacche"]), (1, 4))

    def test_tabella_del_rango_di_viaggio(self):
        attesi = {1: "troublesome", 30: "troublesome", 31: "dangerous", 65: "dangerous", 66: "formidable",
                  90: "formidable", 91: "extreme", 98: "extreme", 99: "epic", 100: "epic"}
        for tiro, rango in attesi.items():
            self.assertEqual(tracce.tira_rango_viaggio(FakeRng(tiro)), (tiro, rango))
