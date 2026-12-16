import threading
import unittest
import uuid
from pathlib import Path

from db_backend import connect
from BECMI.ricompense import ErroreRicompensa, XP_GS, applica_evento, crea_schema, salva_previsione


def inizializza(conn):
	with conn:
		conn.execute('CREATE TABLE avventure (id TEXT PRIMARY KEY)')
		conn.execute('CREATE TABLE personaggi (id INTEGER PRIMARY KEY, nome TEXT UNIQUE NOT NULL, pe INTEGER NOT NULL, mo INTEGER NOT NULL)')
		conn.execute('CREATE TABLE inventario (id INTEGER PRIMARY KEY, personaggio_id INTEGER NOT NULL REFERENCES personaggi(id) ON DELETE CASCADE, oggetto TEXT NOT NULL)')
		conn.execute("INSERT INTO avventure VALUES ('avv')")
		conn.executemany('INSERT INTO personaggi (id, nome, pe, mo) VALUES (?, ?, ?, ?)',
						 [(1, 'Anna', 5, 10), (2, 'Bruno', 10, 20), (3, 'Cora', 15, 30)])
	crea_schema(conn)


class TestRicompense(unittest.TestCase):
	def setUp(self):
		self.conn = connect(':memory:')
		inizializza(self.conn)
		self.nomi = ['Anna', 'Bruno', 'Cora']

	def tearDown(self):
		self.conn.close()

	def saldi(self):
		return [tuple(r) for r in self.conn.execute('SELECT pe, mo FROM personaggi ORDER BY id').fetchall()]

	def quote(self, result):
		return {q['nome']: q for q in result['quote']}

	def test_tabella_gs_e_neutralizzazioni(self):
		previsti = [25, 50, 100, 200, 450, 700, 1100, 1800, 2300, 2900, 3900,
					5000, 5900, 7200, 8400, 10000, 11500, 13000, 15000, 18000,
					20000, 22000, 25000, 33000, 41000, 50000, 62000, 75000,
					90000, 105000, 120000, 135000, 155000]
		gs = ['1/8', '1/4', '1/2'] + [str(i) for i in range(1, 31)]
		self.assertEqual([XP_GS[k] for k in gs], previsti)
		for g, pe in zip(gs, previsti):
			with self.subTest(gs=g):
				result = applica_evento(self.conn, 'avv', {'id': 'gs-' + g, 'tipo': 'mostro',
					'descrizione': 'Neutralizzati', 'cr': g, 'quantita': 2}, ['Anna'], 'Anna')
				self.assertEqual(result['pe_totali'], pe * 2)
		for valore in (0, 10):
			result = applica_evento(self.conn, 'avv', {'id': f'zero-{valore}', 'tipo': 'mostro',
				'descrizione': 'GS zero', 'cr': 0, 'pe_gs_0': valore, 'quantita': 3}, ['Anna'], 'Anna')
			self.assertEqual(result['pe_totali'], valore * 3)
		for cr in ('31', '1/3', '-1', 0.5, True):
			with self.subTest(invalido=cr), self.assertRaises(ErroreRicompensa):
				applica_evento(self.conn, 'avv', {'id': 'err', 'tipo': 'mostro',
					'descrizione': 'Errore', 'cr': cr}, ['Anna'], 'Anna')
		with self.assertRaises(ErroreRicompensa):
			applica_evento(self.conn, 'avv', {'id': 'err', 'tipo': 'mostro',
				'descrizione': 'Errore', 'cr': 0}, ['Anna'], 'Anna')
		self.assertIsNone(self.conn.execute("SELECT 1 FROM ricompense_avventura WHERE evento_id = 'err'").fetchone())

	def test_previsione_applicazione_e_duplicati(self):
		evento = {'id': 'incontro-1', 'tipo': 'mostro', 'descrizione': 'Orchi', 'cr': 1, 'quantita': 2}
		p = salva_previsione(self.conn, 'avv', evento)
		self.assertEqual(p['stato'], 'previsto')
		self.assertEqual(p['quote'], [])
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM quote_ricompense').fetchone()[0], 0)
		self.assertEqual(self.saldi(), [(5, 10), (10, 20), (15, 30)])
		with self.conn:
			self.conn.execute("DELETE FROM personaggi WHERE nome = 'Anna'")
			self.conn.execute("INSERT INTO personaggi VALUES (4, 'Dario', 20, 40)")
		# I dati alterati non sostituiscono la previsione; partecipanti e leader sono attuali.
		r = applica_evento(self.conn, 'avv', {'id': 'incontro-1', 'tipo': 'tesoro', 'valore': 999},
			['Bruno', 'Cora', 'Dario'], 'Dario')
		self.assertEqual(r['stato'], 'applicato')
		self.assertEqual(self.saldi(), [(143, 20), (148, 30), (154, 40)])
		self.assertEqual([self.quote(r)[n]['pe'] for n in ('Bruno', 'Cora', 'Dario')], [133, 133, 134])
		self.assertEqual(self.quote(r)['Dario']['saldo_pe'], 154)
		self.assertIn('Dario: +134 PE', r['report'])
		self.assertTrue(applica_evento(self.conn, 'avv', 'incontro-1')['duplicato'])
		self.assertTrue(salva_previsione(self.conn, 'avv', evento)['duplicato'])
		self.assertEqual(self.saldi(), [(143, 20), (148, 30), (154, 40)])
		e2 = dict(evento, id='incontro-2')
		self.assertFalse(applica_evento(self.conn, 'avv', e2, ['Bruno'], 'Bruno')['duplicato'])
		self.assertEqual(self.saldi(), [(543, 20), (148, 30), (154, 40)])

	def test_previsione_tesoro_bonus_scelto_alla_vittoria(self):
		e = {'id': 'tesoro-previsto', 'tipo': 'tesoro', 'descrizione': 'Scrigno', 'valore': 7,
			 'oggetti': [{'nome': 'Chiave', 'destinatario': 'Cora'}]}
		p = salva_previsione(self.conn, 'avv', e)
		self.assertEqual(p['quote'], [])
		self.assertIsNone(p['pe_totali'])
		with self.assertRaisesRegex(ErroreRicompensa, 'Destinatario'):
			applica_evento(self.conn, 'avv', 'tesoro-previsto', ['Anna', 'Bruno'], 'Anna', True)
		self.assertEqual(self.conn.execute("SELECT stato FROM ricompense_avventura WHERE evento_id = 'tesoro-previsto'").fetchone()[0], 'previsto')
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM quote_ricompense').fetchone()[0], 0)
		self.assertEqual(self.saldi(), [(5, 10), (10, 20), (15, 30)])
		r = applica_evento(self.conn, 'avv', 'tesoro-previsto', ['Bruno', 'Cora'], 'Cora', True)
		self.assertEqual(r['pe_totali'], 7)
		self.assertEqual(self.saldi(), [(5, 10), (13, 23), (19, 34)])
		self.assertEqual(self.quote(r)['Cora']['oggetti'], ['Chiave'])
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM inventario').fetchone()[0], 1)

	def test_oggetto_previsto_destinatario_e_duplicato(self):
		e = {'id': 'oggetto-1', 'tipo': 'oggetto', 'descrizione': 'In una cassa', 'oggetto': "Chiave d'argento"}
		p = salva_previsione(self.conn, 'avv', e)
		self.assertEqual((p['stato'], p['oggetto'], p['destinatario'], p['quote']), ('previsto', "Chiave d'argento", None, []))
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM inventario').fetchone()[0], 0)
		for destinatario in (None, '', 'Cora', 'Manca'):
			with self.subTest(destinatario=destinatario), self.assertRaises(ErroreRicompensa):
				applica_evento(self.conn, 'avv', 'oggetto-1', ['Anna', 'Bruno'], 'Anna', destinatario=destinatario)
			self.assertEqual(self.conn.execute("SELECT stato FROM ricompense_avventura WHERE evento_id = 'oggetto-1'").fetchone()[0], 'previsto')
			self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM quote_ricompense').fetchone()[0], 0)
		r = applica_evento(self.conn, 'avv', {'id': 'oggetto-1', 'tipo': 'oggetto', 'oggetto': 'Falso'},
			['Anna', 'Bruno'], 'Anna', destinatario='Bruno')
		self.assertEqual((r['oggetto'], r['destinatario']), ("Chiave d'argento", 'Bruno'))
		self.assertEqual(self.quote(r)['Anna']['oggetti'], [])
		self.assertEqual(self.quote(r)['Bruno']['oggetti'], ["Chiave d'argento"])
		self.assertEqual((r['pe_totali'], r['mo_totali']), (0, 0))
		self.assertEqual(self.saldi(), [(5, 10), (10, 20), (15, 30)])
		self.assertEqual([tuple(r) for r in self.conn.execute('SELECT personaggio_id, oggetto FROM inventario').fetchall()], [(2, "Chiave d'argento")])
		r = applica_evento(self.conn, 'avv', 'oggetto-1', ['Cora'], 'Cora', destinatario='Cora')
		self.assertTrue(r['duplicato'])
		self.assertEqual(r['destinatario'], 'Bruno')
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM inventario').fetchone()[0], 1)

	def test_oggetto_inatteso_e_validazione(self):
		e = {'id': 'o', 'tipo': 'oggetto', 'descrizione': 'Altare', 'oggetto': 'Amuleto'}
		for bad in [dict(e, oggetto=''), dict(e, oggetto=None), dict(e, valore=0),
					dict(e, cr=1), dict(e, oggetti=[]), dict(e, quantita=2), dict(e, destinatario='Anna')]:
			with self.subTest(evento=bad), self.assertRaises(ErroreRicompensa):
				salva_previsione(self.conn, 'avv', bad)
		with self.assertRaises(ErroreRicompensa):
			applica_evento(self.conn, 'avv', e, ['Anna'], 'Anna')
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM ricompense_avventura').fetchone()[0], 0)
		r = applica_evento(self.conn, 'avv', e, ['Anna', 'Cora'], 'Anna', destinatario='Cora')
		self.assertEqual(self.quote(r)['Cora']['oggetti'], ['Amuleto'])
		self.assertEqual(self.conn.execute('SELECT personaggio_id FROM inventario').fetchone()[0], 3)
		with self.assertRaises(ErroreRicompensa):
			applica_evento(self.conn, 'avv', {'id': 'm', 'tipo': 'mostro', 'descrizione': 'X', 'cr': 1}, ['Anna'], 'Anna', destinatario='Anna')

	def test_oggetto_rollback_transazione_esterna(self):
		e = {'id': 'esterno-oggetto', 'tipo': 'oggetto', 'descrizione': 'X', 'oggetto': 'Pergamena'}
		self.conn.execute("UPDATE personaggi SET mo = 100 WHERE nome = 'Anna'")
		r = applica_evento(self.conn, 'avv', e, ['Anna'], 'Anna', destinatario='Anna')
		self.assertEqual(self.quote(r)['Anna']['oggetti'], ['Pergamena'])
		self.conn.rollback()
		self.assertEqual(self.saldi(), [(5, 10), (10, 20), (15, 30)])
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM inventario').fetchone()[0], 0)
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM quote_ricompense').fetchone()[0], 0)
		self.assertIsNone(self.conn.execute("SELECT 1 FROM ricompense_avventura WHERE evento_id = 'esterno-oggetto'").fetchone())

	def test_oggetto_atomicita_inventario(self):
		e = {'id': 'oggetto', 'tipo': 'oggetto', 'descrizione': 'Prova', 'oggetto': 'Anello'}
		salva_previsione(self.conn, 'avv', e)
		self.conn.execute("CREATE TRIGGER vieta_inventario BEFORE INSERT ON inventario BEGIN SELECT RAISE(ABORT, 'errore'); END")
		self.conn.commit()
		with self.assertRaises(Exception):
			applica_evento(self.conn, 'avv', 'oggetto', ['Anna', 'Bruno'], 'Anna', destinatario='Bruno')
		self.assertEqual(self.conn.execute("SELECT stato FROM ricompense_avventura WHERE evento_id = 'oggetto'").fetchone()[0], 'previsto')
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM quote_ricompense').fetchone()[0], 0)
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM inventario').fetchone()[0], 0)
		self.assertEqual(self.saldi(), [(5, 10), (10, 20), (15, 30)])
		with self.assertRaises(Exception):
			applica_evento(self.conn, 'avv', dict(e, id='nuovo'), ['Anna'], 'Anna', destinatario='Anna')
		self.assertIsNone(self.conn.execute("SELECT 1 FROM ricompense_avventura WHERE evento_id = 'nuovo'").fetchone())

	def test_obiettivo_tesoro_oggetti_e_bonus(self):
		e = {'id': 'missione', 'tipo': 'obiettivo', 'descrizione': 'Salvare villaggio', 'valore': 11}
		r = applica_evento(self.conn, 'avv', e, self.nomi, 'Cora')
		self.assertEqual([self.quote(r)[n]['pe'] for n in self.nomi], [3, 3, 5])
		tesoro = {'id': 'scrigno', 'tipo': 'tesoro', 'descrizione': 'Bottino', 'valore': 8,
				  'oggetti': [{'nome': 'Spada', 'destinatario': 'Anna'}, {'nome': 'Mappa', 'destinatario': 'Cora'}]}
		r = applica_evento(self.conn, 'avv', tesoro, self.nomi, 'Bruno', True)
		self.assertEqual([self.quote(r)[n]['mo'] for n in self.nomi], [2, 4, 2])
		self.assertEqual([self.quote(r)[n]['pe'] for n in self.nomi], [2, 4, 2])
		self.assertEqual(self.saldi(), [(10, 12), (17, 24), (22, 32)])
		self.assertEqual([tuple(r) for r in self.conn.execute('SELECT personaggio_id, oggetto FROM inventario ORDER BY id').fetchall()], [(1, 'Spada'), (3, 'Mappa')])
		self.assertTrue(applica_evento(self.conn, 'avv', 'scrigno')['duplicato'])
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM inventario').fetchone()[0], 2)
		r = applica_evento(self.conn, 'avv', dict(tesoro, id='senza-bonus', oggetti=[]), self.nomi, 'Anna')
		self.assertEqual(r['pe_totali'], 0)

	def test_validazione_e_atomicita(self):
		good = {'id': 'bad', 'tipo': 'tesoro', 'descrizione': 'Oro', 'valore': 5}
		for avv, event, names, leader in [
			('manca', good, ['Anna'], 'Anna'), ('avv', good, ['Anna', 'Manca'], 'Anna'),
			('avv', good, ['Anna', 'Anna'], 'Anna'), ('avv', good, ['Anna'], 'Bruno'),
			('avv', dict(good, valore=-1), ['Anna'], 'Anna'),
			('avv', dict(good, valore=True), ['Anna'], 'Anna'),
			('avv', dict(good, oggetti=[{'nome': 'X', 'destinatario': 'Manca'}]), ['Anna'], 'Anna'),
		]:
			with self.subTest(event=event, names=names), self.assertRaises(ErroreRicompensa):
				applica_evento(self.conn, avv, event, names, leader)
		self.assertEqual(self.saldi(), [(5, 10), (10, 20), (15, 30)])
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM ricompense_avventura').fetchone()[0], 0)
		self.conn.execute("CREATE TRIGGER vieta_bruno BEFORE UPDATE OF pe ON personaggi WHEN OLD.nome = 'Bruno' BEGIN SELECT RAISE(ABORT, 'errore'); END")
		self.conn.commit()
		with self.assertRaises(Exception):
			applica_evento(self.conn, 'avv', good, self.nomi, 'Anna', True)
		self.assertEqual(self.saldi(), [(5, 10), (10, 20), (15, 30)])
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM ricompense_avventura').fetchone()[0], 0)
		self.conn.execute('DROP TRIGGER vieta_bruno')
		self.conn.commit()
		salva_previsione(self.conn, 'avv', good)
		self.conn.execute("CREATE TRIGGER vieta_bruno BEFORE UPDATE OF pe ON personaggi WHEN OLD.nome = 'Bruno' BEGIN SELECT RAISE(ABORT, 'errore'); END")
		self.conn.commit()
		with self.assertRaises(Exception):
			applica_evento(self.conn, 'avv', 'bad', self.nomi, 'Anna', True)
		self.assertEqual(self.conn.execute("SELECT stato FROM ricompense_avventura WHERE evento_id = 'bad'").fetchone()[0], 'previsto')
		self.assertEqual(self.saldi(), [(5, 10), (10, 20), (15, 30)])
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM quote_ricompense').fetchone()[0], 0)

	def test_cascata_e_uscita_personaggio(self):
		e = {'id': 'x', 'tipo': 'obiettivo', 'descrizione': 'X', 'valore': 9}
		salva_previsione(self.conn, 'avv', e)
		with self.conn:
			self.conn.execute("DELETE FROM personaggi WHERE nome = 'Cora'")
		with self.assertRaisesRegex(ErroreRicompensa, 'inesistente'):
			applica_evento(self.conn, 'avv', 'x', self.nomi, 'Anna')
		self.assertEqual(self.conn.execute("SELECT stato FROM ricompense_avventura WHERE evento_id = 'x'").fetchone()[0], 'previsto')
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM quote_ricompense').fetchone()[0], 0)
		applica_evento(self.conn, 'avv', 'x', ['Anna', 'Bruno'], 'Anna')
		self.assertEqual(self.saldi(), [(10, 10), (14, 20)])
		with self.conn:
			self.conn.execute("DELETE FROM avventure WHERE id = 'avv'")
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM ricompense_avventura').fetchone()[0], 0)
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM quote_ricompense').fetchone()[0], 0)

	def test_previsioni_incerte_e_completamento(self):
		eventi = [
			{'id': 'gs-incerto', 'tipo': 'mostro', 'descrizione': 'Creature PDF', 'cr': None, 'quantita': 2},
			{'id': 'pe-incerti', 'tipo': 'obiettivo', 'descrizione': 'Obiettivo PDF', 'valore': None},
			{'id': 'mo-incerte', 'tipo': 'tesoro', 'descrizione': 'Tesoro PDF', 'valore': None,
			 'oggetti': [{'nome': 'Mappa', 'destinatario': 'Anna'}]},
		]
		for evento in eventi:
			with self.subTest(evento=evento):
				r = salva_previsione(self.conn, 'avv', evento)
				self.assertIsNone(r['valore'])
				self.assertEqual(r['quote'], [])
				self.assertIsNone(self.conn.execute('SELECT valore FROM ricompense_avventura WHERE evento_id = ?', (evento['id'],)).fetchone()[0])
				with self.assertRaisesRegex(ErroreRicompensa, 'incerta.*ignoto'):
					applica_evento(self.conn, 'avv', evento['id'], ['Anna'], 'Anna')
				self.assertEqual(self.conn.execute('SELECT stato FROM ricompense_avventura WHERE evento_id = ?', (evento['id'],)).fetchone()[0], 'previsto')
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM quote_ricompense').fetchone()[0], 0)
		self.assertEqual(self.saldi(), [(5, 10), (10, 20), (15, 30)])
		for tentativo in [
			{'id': 'gs-incerto', 'tipo': 'mostro', 'quantita': 3, 'cr': 1},
			{'id': 'gs-incerto', 'tipo': 'tesoro', 'quantita': 2, 'cr': 1},
			{'id': 'gs-incerto', 'tipo': 'mostro', 'quantita': 2, 'cr': 31},
			{'id': 'gs-incerto', 'tipo': 'mostro', 'quantita': 2, 'cr': 0},
			{'id': 'gs-incerto', 'tipo': 'mostro', 'quantita': 2, 'cr': 1, 'descrizione': 'Alterata'},
		]:
			with self.subTest(tentativo=tentativo), self.assertRaises(ErroreRicompensa):
				applica_evento(self.conn, 'avv', tentativo, ['Anna'], 'Anna')
			self.assertEqual(tuple(self.conn.execute("SELECT cr, valore, stato FROM ricompense_avventura WHERE evento_id = 'gs-incerto'").fetchone()), (None, None, 'previsto'))
		self.assertEqual(self.saldi(), [(5, 10), (10, 20), (15, 30)])
		with self.assertRaisesRegex(ErroreRicompensa, 'inesistente'):
			applica_evento(self.conn, 'avv', {'id': 'gs-incerto', 'tipo': 'mostro', 'quantita': 2, 'cr': 1}, ['Manca'], 'Manca')
		self.assertEqual(tuple(self.conn.execute("SELECT cr, valore, stato FROM ricompense_avventura WHERE evento_id = 'gs-incerto'").fetchone()), (None, None, 'previsto'))
		r = applica_evento(self.conn, 'avv', {'id': 'gs-incerto', 'tipo': 'mostro', 'quantita': 2, 'cr': 0, 'pe_gs_0': 10}, ['Anna'], 'Anna')
		self.assertEqual((r['cr'], r['valore'], r['pe_totali']), ('0', 10, 20))
		r = applica_evento(self.conn, 'avv', {'id': 'pe-incerti', 'tipo': 'obiettivo', 'quantita': 1, 'valore': 0}, ['Anna'], 'Anna')
		self.assertEqual(r['pe_totali'], 0)
		with self.assertRaisesRegex(ErroreRicompensa, 'dati noti'):
			applica_evento(self.conn, 'avv', {'id': 'mo-incerte', 'tipo': 'tesoro', 'quantita': 1, 'valore': 8, 'oggetti': []}, ['Anna'], 'Anna')
		r = applica_evento(self.conn, 'avv', {'id': 'mo-incerte', 'tipo': 'tesoro', 'quantita': 1, 'valore': 8}, ['Anna'], 'Anna', True)
		self.assertEqual((r['mo_totali'], r['pe_totali']), (8, 8))
		self.assertEqual(self.saldi(), [(33, 18), (10, 20), (15, 30)])
		self.assertEqual(self.conn.execute('SELECT oggetto FROM inventario').fetchone()[0], 'Mappa')
		self.assertTrue(applica_evento(self.conn, 'avv', 'gs-incerto')['duplicato'])

	def test_incertezza_evento_inatteso_e_campi_omessi(self):
		for e in [
			{'id': 'a', 'tipo': 'mostro', 'descrizione': 'A', 'cr': None},
			{'id': 'b', 'tipo': 'tesoro', 'descrizione': 'B', 'valore': None},
		]:
			with self.subTest(evento=e), self.assertRaisesRegex(ErroreRicompensa, 'incerta'):
				applica_evento(self.conn, 'avv', e, ['Anna'], 'Anna')
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM ricompense_avventura').fetchone()[0], 0)
		for e in [
			{'id': 'x', 'tipo': 'mostro', 'descrizione': 'X'},
			{'id': 'y', 'tipo': 'obiettivo', 'descrizione': 'Y'},
			{'id': 'z', 'tipo': 'mostro', 'descrizione': 'Z', 'cr': None, 'pe_gs_0': 0},
		]:
			with self.subTest(evento=e), self.assertRaises(ErroreRicompensa):
				salva_previsione(self.conn, 'avv', e)

	def test_migrazione_schema_con_quote_e_cascata(self):
		conn = connect(':memory:')
		try:
			with conn:
				conn.execute('CREATE TABLE avventure (id TEXT PRIMARY KEY)')
				conn.execute('CREATE TABLE personaggi (id INTEGER PRIMARY KEY, nome TEXT, pe INTEGER, mo INTEGER)')
				conn.execute('CREATE TABLE inventario (id INTEGER PRIMARY KEY, personaggio_id INTEGER, oggetto TEXT)')
				conn.execute("INSERT INTO avventure VALUES ('avv')")
				conn.execute("INSERT INTO personaggi VALUES (1, 'Anna', 3, 5)")
				conn.execute('''CREATE TABLE ricompense_avventura (
					avventura_id TEXT NOT NULL, evento_id TEXT NOT NULL, tipo TEXT NOT NULL,
					descrizione TEXT NOT NULL, cr TEXT, quantita INTEGER NOT NULL, valore INTEGER NOT NULL CHECK(valore >= 0),
					dettagli TEXT NOT NULL, stato TEXT NOT NULL, PRIMARY KEY(avventura_id, evento_id),
					FOREIGN KEY(avventura_id) REFERENCES avventure(id) ON DELETE CASCADE)''')
				conn.execute('''CREATE TABLE quote_ricompense (avventura_id TEXT NOT NULL, evento_id TEXT NOT NULL,
					personaggio_id INTEGER NOT NULL, nome TEXT NOT NULL, pe INTEGER NOT NULL, mo INTEGER NOT NULL,
					oggetti TEXT NOT NULL, PRIMARY KEY(avventura_id, evento_id, personaggio_id),
					FOREIGN KEY(avventura_id, evento_id) REFERENCES ricompense_avventura(avventura_id, evento_id) ON DELETE CASCADE,
					FOREIGN KEY(personaggio_id) REFERENCES personaggi(id) ON DELETE CASCADE)''')
				conn.execute("INSERT INTO ricompense_avventura VALUES ('avv','old','obiettivo','Old',NULL,1,3,?, 'applicato')", ('{"pe_totali": 3, "mo_totali": 0, "oggetti": []}',))
				conn.execute("INSERT INTO quote_ricompense VALUES ('avv','old',1,'Anna',3,0,'[]')")
				conn.execute('CREATE INDEX quote_test_idx ON quote_ricompense (nome)')
			crea_schema(conn)
			crea_schema(conn)
			self.assertEqual(conn.execute('SELECT COUNT(*) FROM quote_ricompense').fetchone()[0], 1)
			self.assertIsNotNone(conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'quote_test_idx'").fetchone())
			salva_previsione(conn, 'avv', {'id': 'new', 'tipo': 'obiettivo', 'descrizione': 'Nuovo', 'valore': None})
			self.assertIsNone(conn.execute("SELECT valore FROM ricompense_avventura WHERE evento_id = 'new'").fetchone()[0])
			with conn:
				conn.execute("DELETE FROM avventure WHERE id = 'avv'")
			self.assertEqual(conn.execute('SELECT COUNT(*) FROM quote_ricompense').fetchone()[0], 0)
		finally:
			conn.close()

	def test_previsione_valida_avventura_e_dati(self):
		for avv, evento in [
			('inesistente', {'id': 'x', 'tipo': 'mostro', 'descrizione': 'X', 'cr': 1}),
			('avv', {'id': 'x', 'tipo': 'mostro', 'descrizione': 'X', 'cr': 0}),
			('avv', {'id': 'x', 'tipo': 'mostro', 'descrizione': 'X', 'cr': 31}),
			('avv', {'id': 'x', 'tipo': 'tesoro', 'descrizione': 'X', 'valore': -1}),
		]:
			with self.subTest(evento=evento), self.assertRaises(ErroreRicompensa):
				salva_previsione(self.conn, avv, evento)
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM ricompense_avventura').fetchone()[0], 0)

	def test_migrazione_vincolo_tipo_e_quote(self):
		# Simula lo schema della versione precedente con valore nullable ma tipo limitato.
		with self.conn:
			self.conn.execute('DROP TABLE quote_ricompense')
			self.conn.execute('DROP TABLE ricompense_avventura')
			self.conn.execute('''CREATE TABLE ricompense_avventura (
				avventura_id TEXT NOT NULL, evento_id TEXT NOT NULL,
				tipo TEXT NOT NULL CHECK (tipo IN ('mostro', 'obiettivo', 'tesoro')),
				descrizione TEXT NOT NULL, cr TEXT, quantita INTEGER NOT NULL,
				valore INTEGER, dettagli TEXT NOT NULL, stato TEXT NOT NULL,
				PRIMARY KEY(avventura_id, evento_id),
				FOREIGN KEY(avventura_id) REFERENCES avventure(id) ON DELETE CASCADE)''')
			self.conn.execute('''CREATE TABLE quote_ricompense (avventura_id TEXT NOT NULL, evento_id TEXT NOT NULL,
				personaggio_id INTEGER NOT NULL, nome TEXT NOT NULL, pe INTEGER NOT NULL, mo INTEGER NOT NULL,
				oggetti TEXT NOT NULL, PRIMARY KEY(avventura_id, evento_id, personaggio_id),
				FOREIGN KEY(avventura_id, evento_id) REFERENCES ricompense_avventura(avventura_id, evento_id) ON DELETE CASCADE,
				FOREIGN KEY(personaggio_id) REFERENCES personaggi(id) ON DELETE CASCADE)''')
			self.conn.execute("INSERT INTO ricompense_avventura VALUES ('avv','old','obiettivo','Old',NULL,1,3,?, 'applicato')", ('{"pe_totali": 3, "mo_totali": 0, "oggetti": []}',))
			self.conn.execute("INSERT INTO quote_ricompense VALUES ('avv','old',1,'Anna',3,0,'[]')")
		crea_schema(self.conn)
		crea_schema(self.conn)
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM quote_ricompense').fetchone()[0], 1)
		p = salva_previsione(self.conn, 'avv', {'id': 'nuovo', 'tipo': 'oggetto', 'descrizione': 'Baule', 'oggetto': 'Libro'})
		self.assertEqual(p['oggetto'], 'Libro')
		applica_evento(self.conn, 'avv', 'nuovo', ['Anna'], 'Anna', destinatario='Anna')
		with self.conn:
			self.conn.execute("DELETE FROM avventure WHERE id = 'avv'")
		self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM quote_ricompense').fetchone()[0], 0)

	def test_transazione_esterna_senza_commit_annidato(self):
		self.conn.execute("UPDATE personaggi SET mo = 100 WHERE nome = 'Anna'")
		e = {'id': 'esterno', 'tipo': 'obiettivo', 'descrizione': 'X', 'valore': 12}
		applica_evento(self.conn, 'avv', e, ['Anna'], 'Anna')
		self.conn.rollback()
		self.assertEqual(self.saldi(), [(5, 10), (10, 20), (15, 30)])
		self.assertIsNone(self.conn.execute("SELECT 1 FROM ricompense_avventura WHERE evento_id = 'esterno'").fetchone())


class TestConcorrenza(unittest.TestCase):
	def test_oggetto_concorrenza_e_riavvio(self):
		path = Path('test_ricompense_' + uuid.uuid4().hex + '.db')
		try:
			c = connect(str(path))
			inizializza(c)
			salva_previsione(c, 'avv', {'id': 'gemma', 'tipo': 'oggetto', 'descrizione': 'Baule', 'oggetto': 'Gemma'})
			c.close()
			barrier = threading.Barrier(6)
			risultati, errori = [], []
			def worker(destinatario):
				c = connect(str(path))
				try:
					barrier.wait(timeout=10)
					risultati.append(applica_evento(c, 'avv', 'gemma', ['Anna', 'Bruno'], 'Anna', destinatario=destinatario))
				except Exception as exc:
					errori.append(exc)
				finally:
					c.close()
			threads = [threading.Thread(target=worker, args=('Anna' if i % 2 else 'Bruno',)) for i in range(6)]
			for thread in threads:
				thread.start()
			for thread in threads:
				thread.join(timeout=20)
			self.assertFalse(any(thread.is_alive() for thread in threads))
			self.assertEqual(errori, [])
			self.assertEqual(sum(not r['duplicato'] for r in risultati), 1)
			vincitore = next(r['destinatario'] for r in risultati if not r['duplicato'])
			self.assertTrue(all(r['destinatario'] == vincitore for r in risultati))
			c = connect(str(path))
			try:
				r = applica_evento(c, 'avv', 'gemma')
				self.assertTrue(r['duplicato'])
				self.assertEqual(r['destinatario'], vincitore)
				self.assertEqual(self.quote_oggetto(c), [(vincitore, 'Gemma')])
			finally:
				c.close()
		finally:
			for suffix in ('', '-journal', '-wal', '-shm'):
				p = Path(str(path) + suffix)
				if p.exists():
					p.unlink()

	@staticmethod
	def quote_oggetto(conn):
		return [tuple(r) for r in conn.execute('SELECT p.nome, i.oggetto FROM inventario i JOIN personaggi p ON p.id = i.personaggio_id').fetchall()]

	def test_concorrenza_previsione(self):
		path = Path('test_ricompense_' + uuid.uuid4().hex + '.db')
		try:
			c = connect(str(path))
			inizializza(c)
			salva_previsione(c, 'avv', {'id': 'previsto', 'tipo': 'tesoro', 'descrizione': 'X', 'valore': 7})
			c.close()
			barrier = threading.Barrier(6)
			risultati, errori = [], []
			def worker():
				c = connect(str(path))
				try:
					barrier.wait(timeout=10)
					risultati.append(applica_evento(c, 'avv', 'previsto', ['Bruno', 'Cora'], 'Cora', True))
				except Exception as exc:
					errori.append(exc)
				finally:
					c.close()
			threads = [threading.Thread(target=worker) for _ in range(6)]
			for thread in threads:
				thread.start()
			for thread in threads:
				thread.join(timeout=20)
			self.assertFalse(any(thread.is_alive() for thread in threads))
			self.assertEqual(errori, [])
			self.assertEqual(sum(not r['duplicato'] for r in risultati), 1)
			c = connect(str(path))
			self.assertEqual([tuple(r) for r in c.execute('SELECT pe, mo FROM personaggi ORDER BY id').fetchall()],
				[(5, 10), (13, 23), (19, 34)])
			self.assertEqual(c.execute('SELECT COUNT(*) FROM quote_ricompense').fetchone()[0], 2)
			c.close()
		finally:
			for suffix in ('', '-journal', '-wal', '-shm'):
				p = Path(str(path) + suffix)
				if p.exists():
					p.unlink()

	def test_concorrenza_e_riavvio(self):
		path = Path('test_ricompense_' + uuid.uuid4().hex + '.db')
		try:
			conn = connect(str(path))
			inizializza(conn)
			conn.close()
			barrier = threading.Barrier(6)
			risultati, errori = [], []
			def worker():
				c = connect(str(path))
				try:
					barrier.wait(timeout=10)
					risultati.append(applica_evento(c, 'avv', {'id': 'stabile', 'tipo': 'obiettivo',
						'descrizione': 'Scontro', 'valore': 99}, ['Anna', 'Bruno'], 'Anna'))
				except Exception as exc:
					errori.append(exc)
				finally:
					c.close()
			threads = [threading.Thread(target=worker) for _ in range(6)]
			for t in threads:
				t.start()
			for t in threads:
				t.join(timeout=20)
			self.assertFalse(any(t.is_alive() for t in threads))
			self.assertEqual(errori, [])
			self.assertEqual(sum(not r['duplicato'] for r in risultati), 1)
			conn = connect(str(path))
			self.assertTrue(applica_evento(conn, 'avv', 'stabile')['duplicato'])
			self.assertEqual([tuple(r) for r in conn.execute('SELECT pe, mo FROM personaggi ORDER BY id').fetchall()],
							 [(55, 10), (59, 20), (15, 30)])
			conn.close()
		finally:
			for suffix in ('', '-journal', '-wal', '-shm'):
				p = Path(str(path) + suffix)
				if p.exists():
					p.unlink()


if __name__ == '__main__':
	unittest.main()

