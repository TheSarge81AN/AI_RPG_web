import random
import unittest

from IRONSWORN import ironsworn_fork as iw
from IRONSWORN import ironsworn_dadi as dadi
from IRONSWORN import ironsworn_dati as dati
from IRONSWORN.ironsworn_mosse_it import ESITI_MOSSE
from IRONSWORN.ironsworn_oracoli_it import NOMI_ORACOLI, RIGHE_ORACOLI
from IRONSWORN import ironsworn_mosse as mosse
from IRONSWORN import ironsworn_oracoli as oracoli
from IRONSWORN import ironsworn_personaggio as pgmod
from IRONSWORN import ironsworn_sessione as sessione
from IRONSWORN import ironsworn_tracce as tracce

STAT = {"edge": 3, "heart": 2, "iron": 2, "shadow": 1, "wits": 1}
ASSET = ["path/alchemist", "combat_talent/archer", "companion/hound"]

def test_catalogo_italiano_copre_i_dati_classic():
    for key, asset in dati.elenca_asset().items():
        assert dati.nome_asset(key)
        assert all(dati.testo_abilita_asset(key, index) for index in range(len(asset["abilities"])))
    for key, move in dati.elenca_mosse().items():
        assert dati.trova_mossa(dati.nome_mossa(key))[0] == key
        if move["outcomes"]:
            assert len(ESITI_MOSSE[key.split("/")[-1]]) == len(move["outcomes"])
    for key, oracle in dati.elenca_oracoli().items():
        assert NOMI_ORACOLI[key]
        if key != "name/elf":
            assert len(RIGHE_ORACOLI[key]) == len(oracle["rows"])
    assert oracoli.tira_oracolo("Regione", FakeRng(1))["testo"] == "Isole Barriera"
    assert dati.trova_mossa("Adempi al Tuo Giuramento")[0] == dati.trova_mossa("Adempiere al voto")[0]
    track = tracce.nuova_traccia("giuramento", "Proteggere Skerry", "pericoloso")
    assert track["tipo"] == "voto" and tracce.descrivi(track, mostra_id=False).startswith("giuramento · ")


def eroe():
    return pgmod.crea_personaggio("Aela", STAT, ASSET)


class FakeRng(random.Random):
    def __init__(self, *valori: int):
        super().__init__(0)
        self.valori = list(valori)

    def randint(self, a: int, b: int) -> int:
        return self.valori.pop(0)


class DadiTests(unittest.TestCase):
    def test_slancio_negativo_annulla_dado(self):
        esito = dadi.tiro_azione(2, bonus=1, slancio=-3, rng=FakeRng(3, 2, 5))
        self.assertEqual(esito.punteggio, 3)
        self.assertEqual(esito.esito, dadi.COLPO_DEBOLE)
        self.assertTrue(esito.dado_azione_annullato)

    def test_bruciare_slancio(self):
        esito = dadi.tiro_azione(1, slancio=9, rng=FakeRng(1, 5, 6))
        self.assertEqual(esito.esito, dadi.FALLIMENTO)
        self.assertEqual(esito.esito_se_bruci, dadi.COLPO_FORTE)
        self.assertEqual(esito.brucia(9).esito, dadi.COLPO_FORTE)

    def test_bruciare_annulla_solo_il_dado_inferiore(self):
        esito = dadi.tiro_azione(3, slancio=8, rng=FakeRng(1, 5, 8))
        bruciato = esito.brucia(8)
        self.assertEqual(bruciato.esito, dadi.COLPO_DEBOLE)
        self.assertEqual(bruciato.punteggio, 4)
        self.assertEqual(bruciato.slancio_usato, 8)

    def test_slancio_in_parita_non_batte_i_dadi_sfida(self):
        pg = eroe()
        pg["slancio"] = 4
        stato = sessione.nuovo_stato()
        sessione.aggiungi_personaggio(stato, pg)
        output = sessione.esegui_comando(stato, pg["nome"], "/mossa gather_information wits", FakeRng(1, 4, 4))
        self.assertIn("punteggio 2 contro dadi sfida 4 e 4: Fallimento (dadi doppi)", output)
        self.assertIn("Slancio 4 non migliora questo tiro", output)
        self.assertIsNone(sessione.tiro_in_attesa(stato, pg["nome"]))
        self.assertEqual(pg["slancio"], 4)


class PersonaggioTests(unittest.TestCase):
    def test_tre_valori_di_ripristino_dello_slancio(self):
        pg = eroe()
        for impatto, reset in ((None, 2), ("wounded", 1), ("shaken", 0), ("unprepared", 0)):
            with self.subTest(impatto=impatto):
                if impatto:
                    pgmod.imposta_impatto(pg, impatto)
                pgmod.imposta_slancio(pg, 7)
                self.assertEqual(pgmod.brucia_slancio(pg), 7)
                self.assertEqual(pg["slancio"], reset)

    def test_creazione_e_validazione(self):
        pg = eroe()
        self.assertEqual(pg["slancio"], 2)
        with self.assertRaises(ValueError):
            pgmod.crea_personaggio("X", {**STAT, "edge": 2}, ASSET)
        with self.assertRaises(ValueError):
            pgmod.crea_personaggio("X", STAT, ASSET[:2])
        with self.assertRaises(KeyError):
            pgmod.crea_personaggio("X", STAT, ["path/inesistente", "path/rider", "path/wright"])

    def test_impatti_slancio_e_recupero_bloccato(self):
        pg = eroe()
        pgmod.imposta_impatto(pg, "wounded")
        self.assertEqual((pgmod.slancio_max(pg), pgmod.slancio_reset(pg)), (9, 1))
        pgmod.cambia_indicatore(pg, "health", -3)
        self.assertEqual(pgmod.cambia_indicatore(pg, "health", 1), 2)
        self.assertEqual(pgmod.brucia_slancio(pg), 2)
        self.assertEqual(pg["slancio"], 1)

    def test_percorsi_disponibili(self):
        self.assertIn("path/alchemist", pgmod.elenca_percorsi())

    def test_vantaggi_segnano_solo_le_abilita_sbloccate(self):
        pg = eroe()
        pgmod.guadagna_xp(pg, 7)
        pgmod.acquista_asset(pg, "companion/owl")
        self.assertEqual(pgmod.nomi_vantaggi(pg), ["Alchimista", "Arciere", "Segugio", "Gufo"])
        self.assertEqual(pgmod.testo_abilita_sbloccate(pg), "")
        pgmod.abilita_abilita(pg, "companion/owl", 0)
        pgmod.abilita_abilita(pg, "path/alchemist", 1)
        self.assertEqual(pgmod.nomi_vantaggi(pg), ["Alchimista +", "Arciere", "Segugio", "Gufo +"])
        self.assertEqual(pgmod.testo_abilita_sbloccate(pg), (
            "Abilità sbloccate\n\nAlchimista\n• " + dati.testo_abilita_asset("path/alchemist", 1)
            + "\n\nGufo\n• " + dati.testo_abilita_asset("companion/owl", 0)
        ))


class MosseTests(unittest.TestCase):
    def test_caccia_arciere_ordine_libero_e_bonus(self):
        pg = eroe()
        stato = sessione.nuovo_stato()
        sessione.aggiungi_personaggio(stato, pg)
        arco = pg["asset"][1]
        comando = "/mossa rifornisciti cacciando"
        self.assertFalse(pgmod.azione_vantaggio(pg, arco))
        with self.assertRaisesRegex(ValueError, "terza abilità"):
            sessione.esegui_comando(stato, "Aela", comando, FakeRng())
        pgmod.guadagna_xp(pg, 4)
        pgmod.abilita_abilita(pg, arco["id"], 2)
        self.assertEqual(pgmod.nomi_vantaggi(pg)[1], "Arciere +")
        self.assertEqual(pgmod.azione_vantaggio(pg, arco)["command"], comando)
        pgmod.abilita_abilita(pg, arco["id"], 1)
        self.assertEqual(pgmod.nomi_vantaggi(pg)[1], "Arciere ++")
        pgmod.condividi_provviste([pg], 1)
        output = sessione.esegui_comando(stato, "Aela", comando, FakeRng(3, 4, 4))
        self.assertIn("punteggio 5", output)
        self.assertEqual((pg["indicatori"]["supply"], pg["slancio"]), (3, 3))
        pgmod.condividi_provviste([pg], 0)
        self.assertIn("Equipaggiarsi", pgmod.azione_vantaggio(pg, arco)["blocco"])
        with self.assertRaisesRegex(ValueError, "Equipaggiarsi"):
            sessione.esegui_comando(stato, "Aela", comando, FakeRng())

    def test_caccia_slancio_solo_su_successo(self):
        pg = eroe()
        pgmod.guadagna_xp(pg, 2)
        pgmod.abilita_abilita(pg, "combat_talent/archer", 2)
        pgmod.condividi_provviste([pg], 1)
        with self.assertRaises(ValueError):
            mosse.risolvi_azione(pg, "Colpisci", caccia=True, rng=FakeRng())
        for caccia, dadi_tiro, atteso in [(False, (3, 1, 2), 2), (True, (3, 8, 9), 2), (True, (3, 4, 9), 3)]:
            mosse.risolvi_azione(pg, "Rifornisciti", caccia=caccia, rng=FakeRng(*dadi_tiro))
            self.assertEqual(pg["slancio"], atteso)

    def test_battuta_arresto_compensa_solo_il_residuo_e_riprende_la_mossa(self):
        pg = eroe()
        pg["slancio"] = -5
        pg["indicatori"]["spirit"] = 0
        stato = sessione.nuovo_stato()
        sessione.aggiungi_personaggio(stato, pg)
        output = sessione.esegui_comando(stato, pg["nome"], "/stress 2", FakeRng(3, 1, 2))
        scelta = sessione.scelta_mossa_in_attesa(stato, pg["nome"])
        self.assertIn("Battuta d’Arresto", output)
        self.assertEqual(scelta["punti"], 1)
        self.assertEqual((pg["slancio"], pg["indicatori"]["health"]), (-6, 5))
        sessione.esegui_comando(stato, pg["nome"], f"/sceltamossa health {scelta['id']}")
        self.assertEqual((pg["slancio"], pg["indicatori"]["health"]), (-6, 4))
        self.assertEqual(sessione.scelta_mossa_in_attesa(stato, pg["nome"])["fase"], "sopporta")
        with self.assertRaises(ValueError):
            sessione.esegui_comando(stato, pg["nome"], f"/sceltamossa health {scelta['id']}")

    def test_battuta_arresto_rimuove_progresso_in_base_al_grado(self):
        pg = eroe()
        pg["slancio"] = -6
        pg["indicatori"] = {"health": 0, "spirit": 0, "supply": 0}
        stato = sessione.nuovo_stato()
        sessione.aggiungi_personaggio(stato, pg)
        t = tracce.nuova_traccia("viaggio", "Skerry", "extreme")
        tracce.segna_progresso(t, 3)
        stato["tracce"].append(t)
        sessione.esegui_comando(stato, pg["nome"], "/stress 2", FakeRng(3, 1, 2))
        scelta = sessione.scelta_mossa_in_attesa(stato, pg["nome"])
        output = sessione.esegui_comando(stato, pg["nome"], f"/sceltamossa traccia-{t['id']} {scelta['id']}")
        self.assertIn("Perse 4 tacche", output)
        self.assertEqual(t["tacche"], 2)
        self.assertEqual(pg["slancio"], -6)

    def test_seconda_abilita_del_felino_nelle_mosse_di_combattimento(self):
        pg = pgmod.crea_personaggio("Aela", STAT, [*ASSET[:2], "companion/cave_lion"])
        stato = sessione.nuovo_stato()
        sessione.aggiungi_personaggio(stato, pg)
        with self.assertRaisesRegex(ValueError, "seconda abilità"):
            sessione.esegui_comando(stato, pg["nome"], "/mossa Colpisci felino", FakeRng())
        pgmod.guadagna_xp(pg, 2)
        pgmod.abilita_abilita(pg, "companion/cave_lion", 1)
        gruppo = next(g for g in pgmod.comandi_combattimento(pg) if g["label"] == "Manda il felino all’attacco")
        self.assertEqual([m["command"] for m in gruppo["options"]],
                         ["/mossa entra nella mischia felino", "/mossa colpisci felino"])
        output = sessione.esegui_comando(stato, pg["nome"], "/mossa Colpisci felino", FakeRng(3, 5, 6))
        self.assertIn("+Scatto (3)", output)
        self.assertIn("Leone delle caverne: Slancio +2 → 4", output)
        output = sessione.esegui_comando(stato, pg["nome"], "/mossa Entra nella Mischia felino", FakeRng(6, 3, 4))
        self.assertIn("Leone delle caverne: Slancio +2 → 8", output)

    def test_raffica_arciere_valida_abilita_provviste_e_mossa_prima_del_tiro(self):
        pg = eroe()
        stato = sessione.nuovo_stato()
        sessione.aggiungi_personaggio(stato, pg)
        comando = "/mossa scontrati arciere"
        with self.assertRaisesRegex(ValueError, "seconda abilità"):
            sessione.esegui_comando(stato, "Aela", comando, FakeRng())
        pgmod.guadagna_xp(pg, 2)
        pgmod.abilita_abilita(pg, "combat_talent/archer", 1)
        with self.assertRaisesRegex(ValueError, "Colpisci o Scontrati"):
            sessione.esegui_comando(stato, "Aela", "/mossa battiti arciere", FakeRng())
        with self.assertRaisesRegex(ValueError, "Provvista"):
            pg["indicatori"]["supply"] = 0
            sessione.esegui_comando(stato, "Aela", comando, FakeRng())
        gruppi = pgmod.comandi_combattimento(pg, "nemico")
        self.assertEqual([o["command"] for g in gruppi for o in g["options"]], ["/mossa scontrati arco"])
        pg["indicatori"]["supply"] = 1
        sessione.esegui_comando(stato, "Aela", comando, FakeRng(1, 8, 9))
        tiro = sessione.tiro_in_attesa(stato, "Aela")
        output = sessione.esegui_comando(stato, "Aela", f"/ritiroarciere 0 {tiro['id']}", FakeRng())
        self.assertIn("Fallimento", output)
        self.assertNotIn("+2 danni", output)
        self.assertEqual(pg["indicatori"]["supply"], 0)
        self.assertEqual(pg["slancio"], 2)

    def test_tiro_normale_con_arco_usa_scatto_senza_spendere_provviste(self):
        pg = pgmod.crea_personaggio("Aela", STAT, ["path/alchemist", "path/animal_kin", "companion/hound"])
        pg["inventario"] = ["Arco corto"]
        stato = sessione.nuovo_stato()
        sessione.aggiungi_personaggio(stato, pg)
        with self.assertRaisesRegex(ValueError, "con Scatto"):
            sessione.esegui_comando(stato, "Aela", "/mossa colpisci arco ferro", FakeRng())
        gruppo = next(g for g in pgmod.comandi_combattimento(pg) if g["label"] == "Attacco normale con l’arco")
        supply = pg["indicatori"]["supply"]
        for opzione in gruppo["options"]:
            with self.subTest(opzione=opzione):
                output = sessione.esegui_comando(stato, "Aela", opzione["command"], FakeRng(4, 4, 8))
                self.assertIn("+Scatto (3)", output)
                self.assertIn("Attacchi con l’arco.", output)
                self.assertIsNone(sessione.tiro_in_attesa(stato, "Aela"))
                self.assertEqual(pg["indicatori"]["supply"], supply)

    def test_fabbricante_di_frecce_aggiunge_bonus_e_apre_due_scelte_su_forte(self):
        pg = pgmod.crea_personaggio("Aela", STAT, [*ASSET[:2], "combat_talent/fletcher"])
        pg["indicatori"]["supply"] = 3
        stato = sessione.nuovo_stato()
        sessione.aggiungi_personaggio(stato, pg)
        comando = "/mossa procurati un vantaggio fabbrica-frecce ingegno"
        esito = sessione.esegui_comando(stato, "Aela", comando, FakeRng(4, 4, 5))
        self.assertIn("punteggio 6", esito)
        scelta = sessione.scelta_mossa_in_attesa(stato, "Aela")
        self.assertEqual(scelta["fase"], "frecce")
        sessione.esegui_comando(stato, "Aela", f"/sceltamossa provviste {scelta['id']}", FakeRng())
        self.assertEqual(pg["indicatori"]["supply"], 4)
        scelta = sessione.scelta_mossa_in_attesa(stato, "Aela")
        self.assertEqual(scelta["fase"], "scelta")
        sessione.esegui_comando(stato, "Aela", f"/sceltamossa slancio {scelta['id']}", FakeRng())
        self.assertEqual(pg["slancio"], 4)

    def test_face_danger_colpo_forte(self):
        pg = eroe()
        r = mosse.risolvi_azione(pg, "face_danger", "edge", rng=FakeRng(6, 2, 3))
        assert r.esito is not None
        self.assertEqual(r.esito["esito"], dadi.COLPO_FORTE)
        self.assertEqual(pg["slancio"], 3)

    def test_miss_non_cambia_slancio_e_bruciare(self):
        pg = eroe()
        pg["slancio"] = 9
        r = mosse.risolvi_azione(pg, "face_danger", "wits", rng=FakeRng(1, 5, 6))
        self.assertTrue(r.bruciabile)
        r = mosse.risolvi_azione(pg, "face_danger", "wits", brucia=True, rng=FakeRng(1, 5, 6))
        assert r.esito is not None
        self.assertEqual(r.esito["esito"], dadi.COLPO_FORTE)
        self.assertEqual(pg["slancio"], 3)  # reset 2 + 1 per il colpo forte

    def test_scelta_statistica_non_valida(self):
        with self.assertRaises(ValueError):
            mosse.risolvi_azione(eroe(), "gather_information", "iron")

    def test_voto_e_tiro_progresso(self):
        pg = eroe()
        t = tracce.nuova_traccia("voto", "Vendetta", "dangerous")
        for _ in range(5):
            tracce.segna_progresso(t)
        self.assertEqual(t["tacche"], 40)
        r = mosse.risolvi_progresso(pg, t, "fulfill_your_vow", FakeRng(1, 2))
        assert r.esito is not None
        self.assertEqual(r.esito["esito"], dadi.COLPO_FORTE)
        self.assertEqual(pgmod.xp_disponibile(pg), 2)


class OracoliTests(unittest.TestCase):
    def test_tabella_e_si_no(self):
        r = oracoli.tira_oracolo("action", FakeRng(1))
        self.assertEqual((r["tiro"], r["testo"]), (1, "Tramare"))
        self.assertTrue(oracoli.chiedi_oracolo("probabile", FakeRng(75))["si"])
        self.assertFalse(oracoli.chiedi_oracolo("improbabile", FakeRng(26))["si"])
        with self.assertRaises(KeyError):
            oracoli.trova_oracolo("zzz")


class SessioneTests(unittest.TestCase):
    def test_comandi(self):
        stato = sessione.nuovo_stato()
        sessione.aggiungi_personaggio(stato, eroe())
        rng = random.Random(7)
        self.assertIn("Aela", sessione.esegui_comando(stato, "Aela", "/scheda", rng))
        self.assertIn("Giuramento di ferro", sessione.esegui_comando(stato, "Aela", "/voto pericoloso Salvare il villaggio", rng))
        self.assertEqual(len(stato["tracce"]), 1)
        sessione.esegui_comando(stato, "Aela", "/segna salvare 2", rng)
        self.assertEqual(stato["tracce"][0]["tacche"], 16)
        self.assertIn("Successo forte", sessione.esegui_comando(stato, "Aela", "/completa salvare", rng))
        with self.assertRaises(ValueError):
            sessione.esegui_comando(stato, "Aela", "/boh", rng)
        self.assertIn("Aela", sessione.prompt_dm(stato))


class ScelteDopoTiroTests(unittest.TestCase):
    def setUp(self):
        self.stato = sessione.nuovo_stato()
        self.pg = eroe()
        sessione.aggiungi_personaggio(self.stato, self.pg)

    def tira(self, comando, *dadi):
        return sessione.esegui_comando(self.stato, "Aela", comando, FakeRng(*dadi))

    def scegli(self, opzione, *dadi, testo="", attore="Aela"):
        attesa = sessione.scelta_mossa_in_attesa(self.stato, attore)
        comando = sessione.comando_scelta_mossa(attesa)
        argomento = f' "{testo}"' if testo else ""
        return sessione.esegui_comando(
            self.stato, attore, f"/{comando} {opzione} {attesa['id']}{argomento}", FakeRng(*dadi),
        )

    def test_prezzo_danno_una_sola_volta(self):
        self.tira("/prezzo")
        self.scegli("tabella", 60)
        self.assertIn("d100 60", self.tira("/sceltamossa"))
        self.assertEqual(self.pg["indicatori"]["health"], 5)
        precedente = sessione.scelta_mossa_in_attesa(self.stato, "Aela")["id"]
        self.scegli("2", 6, 2, 3)
        self.assertEqual(self.pg["indicatori"]["health"], 3)
        with self.assertRaises(ValueError):
            self.tira(f"/sceltamossa 2 {precedente}")
        self.assertIn("d100 60", self.scegli("slancio"))
        self.assertEqual(self.pg["indicatori"]["health"], 3)
        self.assertIsNone(sessione.scelta_mossa_in_attesa(self.stato, "Aela"))

    def test_prezzo_doppio_con_scelta_intermedia(self):
        self.tira("/prezzo")
        self.scegli("tabella", 99, 68, 69)
        self.scegli("2", 6, 2, 3)
        self.scegli("slancio")
        self.scegli("1", 3, 2, 10)
        self.assertEqual(self.pg["indicatori"]["health"], 3)
        self.assertEqual(self.pg["indicatori"]["spirit"], 4)
        self.assertIsNone(sessione.scelta_mossa_in_attesa(self.stato, "Aela"))

    def test_prezzo_narrativo_senza_costo(self):
        self.tira("/prezzo")
        self.assertIn("d100 77", self.scegli("tabella", 77))
        self.assertIsNone(sessione.scelta_mossa_in_attesa(self.stato, "Aela"))

    def test_provviste_finite_e_costi_individuali(self):
        alleata = pgmod.crea_personaggio("Mara", STAT, ASSET)
        sessione.aggiungi_personaggio(self.stato, alleata)
        self.pg["indicatori"]["supply"] = alleata["indicatori"]["supply"] = 1
        self.tira("/mossa affronta un pericolo scatto", 4, 3, 9)
        self.scegli("scorte")
        for pg in (alleata, self.pg):
            self.assertEqual(pg["indicatori"]["supply"], 0)
            self.assertTrue(pg["impatti"]["unprepared"])
            self.assertEqual((pgmod.slancio_max(pg), pgmod.slancio_reset(pg)), (9, 1))
        with self.assertRaisesRegex(ValueError, "Equipaggiarsi"):
            self.tira("/mossa Rifornisciti")
        self.tira("/mossa affronta un pericolo scatto", 4, 3, 9)
        self.scegli("scorte")
        self.scegli("health")
        self.scegli("momentum", attore="Mara")
        self.assertEqual(self.pg["indicatori"]["health"], 4)
        self.assertEqual(alleata["slancio"], 1)
        self.tira("/mossa Soggiorna", 3, 1, 8)
        self.scegli("equipaggiarsi")
        self.scegli("conferma")
        for pg in (alleata, self.pg):
            self.assertFalse(pg["impatti"]["unprepared"])
            self.assertEqual(pg["indicatori"]["supply"], 1)
        self.tira("/mossa Rifornisciti", 6, 1, 2)
        self.assertEqual(alleata["indicatori"]["supply"], 3)

    def test_legame_solo_alla_partenza(self):
        viaggio = tracce.nuova_traccia("viaggio", "Costa", "pericoloso")
        self.stato["tracce"].append(viaggio)
        for tappa in (1, 2):
            risultato = self.tira("/mossa Intraprendi un Viaggio con-legame", 3, 1, 8)
            self.assertIn("punteggio 5", risultato)
            if tappa == 1:
                self.scegli("traccia-" + viaggio["id"])
            else:
                with self.assertRaisesRegex(ValueError, "disponibile"):
                    self.scegli("traccia-" + viaggio["id"])

    def test_rifornimento_debole_addebita_solo_le_provviste_mancanti(self):
        self.pg["indicatori"]["supply"] = 4
        self.tira("/mossa Rifornisciti", 3, 1, 8)
        with self.assertRaisesRegex(ValueError, "non è disponibile"):
            self.scegli("2")
        self.scegli("1")
        self.assertEqual((self.pg["indicatori"]["supply"], self.pg["slancio"]), (5, 1))

    def test_guarisci_debole_applica_la_cura_al_destinatario(self):
        alleata = pgmod.crea_personaggio("Mara", STAT, ASSET)
        alleata["indicatori"]["health"] = 1
        pgmod.imposta_impatto(alleata, "wounded")
        sessione.aggiungi_personaggio(self.stato, alleata)
        self.tira('/mossa Guarisci "su=Mara"', 3, 1, 8)
        self.assertEqual(alleata["indicatori"]["health"], 1)
        self.scegli("provviste")
        self.assertEqual((alleata["indicatori"]["health"], self.pg["indicatori"]["supply"]), (3, 4))
        self.assertFalse(alleata["impatti"]["wounded"])

    def test_accampati_e_bonus_del_viaggio_si_applicano_una_volta(self):
        self.pg["indicatori"].update(supply=3, spirit=2)
        self.tira("/mossa Accampati", 5, 1, 6)
        self.scegli("prepararsi")
        self.assertEqual(self.pg["indicatori"]["spirit"], 2)
        self.scegli("rilassarsi")
        self.assertEqual(self.pg["indicatori"]["spirit"], 3)
        viaggio = tracce.nuova_traccia("viaggio", "Costa", "pericoloso")
        self.stato["tracce"].append(viaggio)
        risultato = self.tira("/mossa Intraprendi un Viaggio", 3, 1, 8)
        self.assertIn("punteggio 5", risultato)
        self.assertEqual(viaggio["tacche"], 0)
        self.scegli(f"traccia-{viaggio['id']}")
        self.assertEqual((viaggio["tacche"], self.pg["indicatori"]["supply"]), (8, 2))
        self.assertEqual(self.stato["bonus_mossa"]["Aela"], [])

    def test_soggiorno_di_gruppo_ripartisce_le_scelte_e_applica_il_focus(self):
        alleata = pgmod.crea_personaggio("Mara", STAT, ASSET)
        sessione.aggiungi_personaggio(self.stato, alleata)
        self.pg["indicatori"]["spirit"] = 1
        alleata["indicatori"]["health"] = 2
        self.tira("/mossa Soggiorna con-alleati", 3, 1, 8)
        self.scegli("socializzare")
        self.scegli("socializzare", 3, 1, 8)
        self.assertEqual(self.pg["indicatori"]["spirit"], 4)
        self.assertIsNone(sessione.scelta_mossa_in_attesa(self.stato, "Aela"))
        self.scegli("riprendersi", attore="Mara")
        risultato = self.scegli("conferma", attore="Mara")
        self.assertEqual(alleata["indicatori"]["health"], 4)
        self.assertIn("Recupero di Aela", risultato)

    def test_soggiorno_puo_rimuovere_una_condizione_e_recuperare_la_risorsa(self):
        self.pg["indicatori"]["health"] = 1
        pgmod.imposta_impatto(self.pg, "wounded")
        self.tira("/mossa Soggiorna", 6, 1, 4)
        self.scegli("guarire")
        self.scegli("riprendersi")
        self.scegli("conferma")
        self.assertFalse(self.pg["impatti"]["wounded"])
        self.assertEqual(self.pg["indicatori"]["health"], 4)

    def test_finisci_la_lotta_attende_la_scelta_di_danno_e_il_suo_esito(self):
        scontro = tracce.nuova_traccia("combattimento", "Duello", "pericoloso")
        scontro["tacche"] = 20
        self.stato["tracce"].append(scontro)
        self.tira("/mossa Colpisci arco", 4, 3, 9)
        with self.assertRaisesRegex(ValueError, "successo forte"):
            self.tira("/completa Duello")
        with self.assertRaisesRegex(ValueError, "Scontrati"):
            self.tira("/mossa Colpisci arco")
        self.tira("/mossa Scontrati arco", 5, 1, 4)
        self.scegli("danno")
        with self.assertRaisesRegex(ValueError, "Colpisci"):
            self.tira("/mossa Scontrati arco")
        self.tira("/completa Duello", 3, 8)
        self.assertFalse(scontro["completata"])
        self.scegli("danno", 4, 1, 6, testo="1")
        self.assertEqual(self.pg["indicatori"]["health"], 4)
        self.scegli("recupero")
        self.assertEqual((self.pg["indicatori"]["health"], self.pg["slancio"]), (5, 1))
        self.assertTrue(scontro["completata"])

    def test_affronta_la_morte_collega_il_fardello_al_giuramento(self):
        self.tira("/mossa Affronta la Morte", 3, 1, 8)
        self.scegli("giuramento", 5, 1, 4, testo="spaventoso Riportare la reliquia")
        giuramento = self.stato["tracce"][0]
        self.assertEqual(giuramento["fardello"], "cursed")
        self.assertTrue(self.pg["impatti"]["cursed"])
        giuramento["tacche"] = 20
        self.tira('/completa "Riportare la reliquia"', 1, 3)
        self.assertFalse(self.pg["impatti"]["cursed"])


class DatabaseTests(unittest.TestCase):
    def test_tabella_indipendente(self):
        import db_backend
        from IRONSWORN.ironsworn_db import IronswornDatabase
        conn = db_backend.connect(":memory:")
        db = IronswornDatabase(conn)
        pg = eroe()
        db.crea(pg, 7)
        with self.assertRaises(ValueError):
            db.crea(eroe() | {"nome": "aela"}, 8)
        pg["slancio"] = 5
        db.salva(pg)
        loaded = db.carica("AELA")
        assert loaded is not None
        self.assertEqual(loaded["slancio"], 5)
        self.assertEqual(db.proprietario("aela"), 7)
        self.assertEqual(len(db.elenca(7)), 1)
        self.assertEqual(db.elenca(8), [])
        db.elimina("Aela")
        self.assertIsNone(db.carica("Aela"))
        tabelle = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        self.assertNotIn("personaggi", tabelle)


if __name__ == "__main__":
    unittest.main()

