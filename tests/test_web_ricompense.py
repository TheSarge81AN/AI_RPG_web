import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCENARIO = r'''
import json
import os
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch
import web_py.web_main as web
from BECMI import ricompense

owner = web.AUTH_STORE.authenticate('owner', 'Owner-password-123')
player = web.AUTH_STORE.add_user('player', 'Player-password-123')
for name in ('Thorin', 'Elara', 'Kael'):
	_, hero = web.game.normalizza_personaggio_json(name, {})
	hero.update(pf_attuali=4, pf_max=9, mo=10, pe=0)
	web.DB.salva_personaggio(hero)
	web.AUTH_STORE.claim_character(owner['id'], name)
adventure = {'id': 'rewards', 'titolo': 'Test', 'eroe': 'Thorin',
			 'party': ['Thorin', 'Elara', 'Kael'], 'storia': [],
			 'stato_dungeon': {'ricompense_versione': 1, 'regole_aggiuntive': []}}
web.DB.salva_metadati_avventura(adventure)
web.AUTH_STORE.add_adventure_owner(owner['id'], 'rewards')
web.AUTH_STORE.add_member(owner['id'], 'rewards')
web.AUTH_STORE.add_member(player['id'], 'rewards')
web.AUTH_STORE.set_member_character(owner['id'], 'rewards', 'Thorin')
response_text = ''
attachments = []
requests_dm = []
def dm(history, key, prompt, **kwargs):
	attachments.append(kwargs.get('pdf_path'))
	requests_dm.append((history[-1]['parts'][0]['text'], prompt))
	if 'Analizza il modulo riservato' in prompt:
		return json.dumps([{'id':'sala-1', 'tipo':'mostro', 'descrizione':'SEGRETO riservato', 'cr':None, 'quantita':1},
						   {'id':'sala-2', 'tipo':'tesoro', 'descrizione':'Baule nascosto', 'valore':5},
						   {'id':'sala-3', 'tipo':'oggetto', 'descrizione':'Dentro il baule', 'oggetto':'Mantello magico'}])
	return response_text

with patch.object(web.game, 'chiama_gemini', dm), patch.object(web.game, 'suona'), web.ThreadingHTTPServer(('127.0.0.1', 0), web.WebHandler) as server:
	thread = threading.Thread(target=server.serve_forever, daemon=True)
	thread.start()
	cookie = ''
	def post(path, payload):
		global cookie
		request = Request(f'http://127.0.0.1:{server.server_port}{path}', json.dumps(payload).encode(), {'Content-Type': 'application/json', 'Cookie': cookie})
		with urlopen(request, timeout=5) as response:
			cookie = response.headers.get('Set-Cookie', '').split(';')[0] or cookie
			return json.load(response)
	def request(path, payload, session=''):
		req = Request(f'http://127.0.0.1:{server.server_port}{path}', json.dumps(payload).encode(), {'Content-Type': 'application/json', 'Cookie': session})
		try:
			response = urlopen(req, timeout=5)
		except HTTPError as exc:
			response = exc
		with response:
			return response.status, json.load(response), response.headers.get('Set-Cookie', '').split(';')[0]
	def action(text):
		return post('/api/action', {'adventure_id': 'rewards', 'action': text})['adventure']['storia'][-1]['text']
	def values():
		heroes = web.DB.carica_tutti_personaggi()
		return [(heroes[n]['pe'], heroes[n]['mo']) for n in ('Thorin', 'Elara', 'Kael')]
	try:
		post('/api/login', {'username': 'owner', 'password': 'Owner-password-123'})
		_, _, player_cookie = request('/api/login', {'username': 'player', 'password': 'Player-password-123'})
		status, result, _ = request('/api/adventure/rewards', {'adventure_id':'rewards'}, cookie)
		assert status == 200 and result['rewards'] == [], result
		status, _, _ = request('/api/adventure/rewards', {'adventure_id':'rewards'}, player_cookie)
		assert status == 403
		status, _, _ = request('/api/adventure/rewards', {'adventure_id':'rewards'})
		assert status == 401
		assert 'id="rewardsBtn"' in web.PAGE and 'id="rewardsDialog"' in web.PAGE
		legacy = ('Quattro scheletri (GS 1/4, 50 XP ciascuno) avanzano.\n\n'
			'[Ricompense - risultato del motore]\nEvento previsto\nThorin: +50 PE, +0 MO\n\n'
			'La torcia si spegne.')
		web.DB.aggiungi_messaggio('rewards', 'model', legacy)
		assert web.safe_adventures()['rewards']['storia'][-1]['parts'][0]['text'] == (
			'Quattro scheletri avanzano.\n\nLa torcia si spegne.')
		assert web.DB.carica_tutte_avventure()['rewards']['storia'][-1]['parts'][0]['text'] == legacy
		response_text = 'Un mostro cade.\n[RICOMPENSA DM: non-registrato|mostro|Mostro|1/4|1|Thorin,Elara,Kael]'
		story = action('Thorin: attacca.')
		assert values() == [(0,10),(0,10),(0,10)] and story == 'Un mostro cade.', story
		response_text = 'Due goblin (GS 1/4, 50 XP ciascuno) compaiono.\n[INCONTRO DM: goblin-corridoio|Due goblin|1/4|2]\n[RICOMPENSA DM: goblin-corridoio|mostro|Due goblin|1/4|2|Thorin,Elara,Kael]'
		story = action('Thorin: avanza.')
		assert values() == [(0,10),(0,10),(0,10)], values()
		assert story == 'Due goblin compaiono.', story
		row = web.DB.conn.execute("SELECT stato FROM ricompense_avventura WHERE avventura_id = ? AND evento_id = ?", ('rewards','goblin-corridoio')).fetchone()
		assert row['stato'] == 'previsto', row
		status, result, _ = request('/api/adventure/rewards', {'adventure_id':'rewards'}, cookie)
		assert status == 200 and result['rewards'] == [], result
		response_text = 'Due goblin vengono uccisi.\n[RICOMPENSA DM: goblin-corridoio|mostro|Due goblin|1/4|2|Thorin,Elara,Kael]'
		story = action('Thorin: attacca.')
		assert values() == [(34,10),(33,10),(33,10)], values()
		assert story == 'Due goblin vengono uccisi.', story
		status, result, _ = request('/api/adventure/rewards', {'adventure_id':'rewards'}, cookie)
		assert status == 200 and len(result['rewards']) == 1, result
		reward = result['rewards'][0]
		assert reward['id'] == 'goblin-corridoio' and reward['gs'] == '1/4' and reward['quantita'] == 2, reward
		assert {q['nome']: (q['pe'], q['mo'], q['oggetti']) for q in reward['quote']} == {'Thorin': (34,0,[]), 'Elara': (33,0,[]), 'Kael': (33,0,[])}, reward
		story = action('Thorin: proseguo.')
		assert values() == [(34,10),(33,10),(33,10)] and story == 'Due goblin vengono uccisi.', story
		response_text = 'Raccogliete il tesoro.\n[RICOMPENSA DM: tesoro-stanza|tesoro|Scrigno|5|1|Thorin,Elara,Kael]'
		action('Thorin: raccogliamo il tesoro.')
		assert values() == [(34,13),(33,11),(33,11)], values()
		response_text = 'Thorin paga.\n[RICOMPENSA DM: pagamento|tesoro|Monete|5|1|Thorin,Elara,Kael]'
		story = action('Thorin: paga 5 monete.')
		assert values() == [(34,13),(33,11),(33,11)], values()
		assert story.startswith('Thorin paga.') and 'Ricompense - risultato del motore' not in story, story
		response_text = '[Thorin | PF: 4/9 | CA: 3 | MO: 13 | PE: 9999]'
		action('Thorin: osservo.')
		assert values()[0] == (34,13), values()
		with web.DB.conn:
			count = web.DB.conn.execute("SELECT COUNT(*) FROM ricompense_avventura WHERE avventura_id = ?", ('rewards',)).fetchone()[0]
		assert count == 2, count
		web.DB.elimina_avventura('rewards')
		assert values() == [(34,13),(33,11),(33,11)]
		assert web.DB.conn.execute("SELECT COUNT(*) FROM ricompense_avventura").fetchone()[0] == 0
		module_dir = os.environ['DND_DATA_DIR']
		with open(os.path.join(module_dir, 'modulo.pdf'), 'wb') as module:
			module.write(b'test')
		response_text = 'La scena iniziale.'
		with patch.object(web.game, 'MODULI_DIR', module_dir), patch.object(web.game, 'prepara_contenuto_modulo', return_value=('Modulo riservato', None)):
			created = post('/api/adventure', {'titolo':'Nuova', 'party':['Thorin','Elara','Kael'], 'modulo':'modulo.pdf', 'regole_aggiuntive':['pe_oro']})['adventure']
		assert values() == [(34,13),(33,11),(33,11)], values()
		assert 'SEGRETO' not in json.dumps(created, ensure_ascii=False)
		assert 'cripta' not in requests_dm[-1][0].lower()
		assert 'Modulo riservato' in requests_dm[-1][1] and attachments[-1] is None
		rows = web.DB.conn.execute('SELECT evento_id, cr, valore, stato FROM ricompense_avventura WHERE avventura_id = ? ORDER BY evento_id', (created['id'],)).fetchall()
		assert [(r['evento_id'],r['cr'],r['valore'],r['stato']) for r in rows] == [('sala-2',None,5,'previsto'),('sala-3',None,0,'previsto')], rows
		status, result, _ = request('/api/adventure/rewards', {'adventure_id':created['id']}, cookie)
		assert status == 200 and result['rewards'] == [] and 'SEGRETO' not in json.dumps(result), result
		status, _, _ = request('/api/adventure/rewards', {'adventure_id':created['id']}, player_cookie)
		assert status == 403
		response_text = 'Il nemico è morto.\n[RICOMPENSA DM: sala-1|mostro|SEGRETO riservato|1/4|1|Thorin,Elara,Kael]'
		result = post('/api/action', {'adventure_id':created['id'], 'action':'Thorin: attacca.'})
		assert result['adventure']['storia'][-1]['text'] == 'Il nemico è morto.', result
		assert values() == [(34,13),(33,11),(33,11)], values()
		premio = response_text
		response_text = 'Il nemico compare.\n[INCONTRO DM: sala-1|SEGRETO riservato|?|1]\n' + premio.split('\n')[1]
		result = post('/api/action', {'adventure_id':created['id'], 'action':'Thorin: avanza.'})
		assert result['adventure']['storia'][-1]['text'] == 'Il nemico compare.', result
		assert values() == [(34,13),(33,11),(33,11)], values()
		response_text = premio
		result = post('/api/action', {'adventure_id':created['id'], 'action':'Thorin: attacca.'})
		assert values() == [(52,13),(49,11),(49,11)], (values(), result)
		status, rewards_result, _ = request('/api/adventure/rewards', {'adventure_id':created['id']}, cookie)
		assert status == 200 and len(rewards_result['rewards']) == 1 and 'Baule nascosto' not in json.dumps(rewards_result), rewards_result
		assert values() == [(52,13),(49,11),(49,11)], values()
		response_text = 'Il tesoro viene raccolto.\n[RICOMPENSA DM: sala-2|tesoro|Baule|5|1|Thorin,Elara,Kael]'
		post('/api/action', {'adventure_id':created['id'], 'action':'Thorin: raccogliamo.'})
		assert values() == [(55,16),(50,12),(50,12)], values()
		status, result, _ = request('/api/adventure/rewards', {'adventure_id':created['id']}, cookie)
		treasure = next(r for r in result['rewards'] if r['id'] == 'sala-2')
		assert status == 200 and {q['nome']: (q['pe'], q['mo']) for q in treasure['quote']} == {'Thorin': (3,3), 'Elara': (1,1), 'Kael': (1,1)}, result
		response_text = 'Elara prende il mantello.\n[RICOMPENSA DM: sala-3|oggetto|Mantello magico|Elara|1|Elara]'
		for _ in range(2):
			post('/api/action', {'adventure_id':created['id'], 'action':'Elara: prendo il mantello.'})
		assert web.DB.carica_tutti_personaggi()['Elara']['equip'].count('Mantello magico') == 1
		status, result, _ = request('/api/adventure/rewards', {'adventure_id':created['id']}, cookie)
		object_reward = next(r for r in result['rewards'] if r['id'] == 'sala-3')
		assert status == 200 and object_reward['quote'][0]['oggetti'] == ['Mantello magico'], result
		assert len(result['rewards']) == 3, result
		response_text = 'La missione Ã¨ compiuta.\n[RICOMPENSA DM: missione-extra|obiettivo|Villaggio salvato|10|1|Thorin,Elara,Kael]'
		for _ in range(2):
			post('/api/action', {'adventure_id':created['id'], 'action':'Thorin: concludo la missione.'})
		assert values() == [(59,16),(53,12),(53,12)], values()
		assert post('/api/delete', {'adventure_id': created['id']})['ok']
		assert web.DB.conn.execute('SELECT COUNT(*) FROM ricompense_avventura WHERE avventura_id = ?', (created['id'],)).fetchone()[0] == 0
		assert web.DB.conn.execute('SELECT COUNT(*) FROM quote_ricompense WHERE avventura_id = ?', (created['id'],)).fetchone()[0] == 0
		assert 'Mantello magico' in web.DB.carica_tutti_personaggi()['Elara']['equip']
		assert values() == [(59,16),(53,12),(53,12)]
		response_text = ('Uno scheletro sbuca dalla nicchia.\n[INCONTRO DM: +1|Scheletro della nicchia|1/4|1]\n'
			'[RICOMPENSA DM: +1|mostro|Scheletro della nicchia|1/4|1|Thorin]')
		module_file = os.path.join(module_dir, 'modulo.pdf')
		with patch.object(web.game, 'MODULI_DIR', module_dir), patch.object(web.game, 'prepara_contenuto_modulo', return_value=('', 'base64')):
			scanned = post('/api/adventure', {'titolo':'Scansione', 'party':['Thorin'], 'modulo':'modulo.pdf'})['adventure']
		assert attachments[-2:] == [module_file, module_file], attachments[-2:]
		assert scanned['modulo_pdf'] == 'modulo.pdf' and module_dir not in requests_dm[-1][1]
		assert scanned['storia'][-1]['text'] == 'Uno scheletro sbuca dalla nicchia.', scanned
		assert values() == [(59,16),(53,12),(53,12)], values()
		rows = web.DB.conn.execute("SELECT descrizione, stato FROM ricompense_avventura "
			"WHERE avventura_id = ? AND tipo = 'mostro'", (scanned['id'],)).fetchall()
		assert [tuple(row) for row in rows] == [('Scheletro della nicchia', 'previsto')], rows
		response_text = 'La galleria continua.'
		post('/api/action', {'adventure_id': scanned['id'], 'action':'Thorin: proseguo.'})
		assert attachments[-1] == module_file
		ricompense.salva_previsione(web.DB.conn, scanned['id'], {'id':'sala-1', 'tipo':'mostro',
			'descrizione':'SEGRETO riservato', 'cr':None, 'quantita':1}, incontro_comparso=False)
		assert 'SEGRETO riservato' not in web.ricompense_web.prompt(web.DB.conn, scanned['id'])
		marker = '[INCONTRO DM: sala-1|Scheletri del corridoio laterale|1/4|4]'
		response_text = f'Compaiono quattro scheletri.\n{marker}\n{marker}\n' + (
			'[RICOMPENSA DM: sala-1|mostro|Scheletri del corridoio laterale|1/4|4|Thorin]')
		result = post('/api/action', {'adventure_id': scanned['id'], 'action':'Thorin: avanza.'})
		assert result['adventure']['storia'][-1]['text'] == 'Compaiono quattro scheletri.', result
		rows = web.DB.conn.execute("SELECT evento_id, stato, cr, quantita FROM ricompense_avventura "
			"WHERE avventura_id = ? AND tipo = 'mostro' AND descrizione <> ? ORDER BY evento_id",
			(scanned['id'], 'Scheletro della nicchia')).fetchall()
		assert len(rows) == 2, rows
		nuovo, catalogo = rows
		assert nuovo['evento_id'].startswith('incontro-') and tuple(nuovo)[1:] == ('previsto', '1/4', 4), nuovo
		assert tuple(catalogo) == ('sala-1', 'previsto', None, 1), catalogo
		assert values() == [(59,16),(53,12),(53,12)], values()
		assert web.DB.conn.execute("SELECT COUNT(*) FROM quote_ricompense WHERE avventura_id = ?",
			(scanned['id'],)).fetchone()[0] == 0
		response_text = ('Tre scheletri cadono.\n'
			f'[RICOMPENSA DM: {nuovo["evento_id"]}|mostro|Scheletri del corridoio laterale|1/4|3|Thorin]')
		post('/api/action', {'adventure_id': scanned['id'], 'action':'Thorin: attacca.'})
		assert values() == [(59,16),(53,12),(53,12)], values()
		response_text = ('Gli scheletri cadono.\n'
			f'[RICOMPENSA DM: {nuovo["evento_id"]}|mostro|Scheletri del corridoio laterale|1/4|4|Thorin]')
		for _ in range(2):
			post('/api/action', {'adventure_id': scanned['id'], 'action':'Thorin: attacca.'})
		assert values() == [(259,16),(53,12),(53,12)], values()
		applied = web.DB.conn.execute("SELECT stato FROM ricompense_avventura WHERE avventura_id = ? "
			"AND evento_id = ?", (scanned['id'], nuovo['evento_id'])).fetchone()
		assert applied['stato'] == 'applicato', applied
		response_text = ('Compaiono altri quattro scheletri.\n'
			'[INCONTRO DM: +1|Scheletri del corridoio laterale|1/4|4]')
		post('/api/action', {'adventure_id': scanned['id'], 'action':'Thorin: prosegue.'})
		pending = web.DB.conn.execute("SELECT evento_id FROM ricompense_avventura WHERE avventura_id = ? "
			"AND descrizione = ? AND stato = 'previsto'", (scanned['id'], 'Scheletri del corridoio laterale')).fetchall()
		assert len(pending) == 1 and pending[0]['evento_id'] != nuovo['evento_id'], pending
		assert values() == [(259,16),(53,12),(53,12)], values()
	finally:
		server.shutdown()
		thread.join()
		web.DB.chiudi()
'''


class TestWebRicompense(unittest.TestCase):
	def test_eventi_e_persistenza(self):
		with tempfile.TemporaryDirectory() as directory:
			env = os.environ.copy()
			env.pop('RENDER', None)
			env.pop('RENDER_SERVICE_ID', None)
			env.update(DND_DATA_DIR=directory, DB_LOCATION='local', WEB_USERNAME='owner',
					   DnD_USER_PASSWORD='Owner-password-123', GEMINI_API_KEY='fake-for-test')
			run = subprocess.run([sys.executable, '-B', '-c', SCENARIO], cwd=Path(__file__).resolve().parents[1],
								 env=env, capture_output=True, text=True, timeout=30)
		self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == '__main__':
	unittest.main()

