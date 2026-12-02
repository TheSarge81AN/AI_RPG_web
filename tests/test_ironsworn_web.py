import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCENARIO = r"""
import json
import threading
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import web_py.web_main as web
from IRONSWORN import ironsworn_personaggio as pgmod

STAT = {"edge": 3, "heart": 2, "iron": 2, "shadow": 1, "wits": 1}
ASSET = ["path/alchemist", "combat_talent/archer", "companion/hound"]
prompts = []

def fake_gemini(storia, key, system_prompt, pdf_path=None, desc_attesa=""):
	prompts.append((storia[-1]["parts"][0]["text"], system_prompt))
	return "Il vento freddo soffia sulle Terre del Ferro."

web.game.chiama_gemini = fake_gemini
alice = web.AUTH_STORE.add_user('alice', 'Alice-password-123')
bob = web.AUTH_STORE.add_user('bob', 'Bob-password-1234')
web.IRONSWORN_DB.crea(pgmod.crea_personaggio("Aela", STAT, ASSET), alice['id'])
web.IRONSWORN_DB.crea(pgmod.crea_personaggio("Brenn", STAT, ASSET), bob['id'])
for name in ('Thorin', 'Aela'):
	_, hero = web.game.normalizza_personaggio_json(name, {})
	web.DB.salva_personaggio(hero)
	web.AUTH_STORE.claim_character(alice['id'], name)
web.DB.salva_metadati_avventura({'id': 'legacy', 'titolo': 'Avventura precedente', 'eroe': 'Thorin',
	'party': ['Thorin'], 'storia': [], 'stato_dungeon': {}})
web.DB.aggiungi_messaggio('legacy', 'model', 'Cronaca precedente')
web.AUTH_STORE.add_adventure_owner(alice['id'], 'legacy')
web.AUTH_STORE.add_member(alice['id'], 'legacy')
with web.AUTH_STORE._connect() as conn:
	conn.execute('UPDATE web_character_owners SET character_name = ? WHERE character_name = ?', ('thorin', 'Thorin'))
dnd_before = set(web.safe_characters())

with web.ThreadingHTTPServer(('127.0.0.1', 0), web.WebHandler) as server:
	thread = threading.Thread(target=server.serve_forever, daemon=True)
	thread.start()
	def request(path, cookie='', data=None):
		headers = {'Cookie': cookie}
		payload = None
		if data is not None:
			headers['Content-Type'] = 'application/json'
			payload = json.dumps(data).encode()
		req = Request(f'http://127.0.0.1:{server.server_port}{path}', payload, headers)
		try:
			response = urlopen(req, timeout=5)
		except HTTPError as exc:
			response = exc
		with response:
			return response.status, json.load(response), response.headers.get('Set-Cookie', '').split(';')[0]
	try:
		_, _, a = request('/api/login', data={'username': 'alice', 'password': 'Alice-password-123'})
		_, _, b = request('/api/login', data={'username': 'bob', 'password': 'Bob-password-1234'})
		status, state, _ = request('/api/state', a)
		assert status == 200 and 'Thorin' in [p['nome'] for p in state['my_characters']], state
		legacy = next(x for x in state['adventures'] if x['id'] == 'legacy')
		assert legacy['motore'] == 'dnd' and legacy['joined'] and legacy['storia'][0]['text'] == 'Cronaca precedente', legacy
		status, data, _ = request('/api/adventure', a, {'motore': 'ironsworn', 'party': ['Brenn']})
		assert status == 403, data
		status, data, _ = request('/api/adventure', a, {'motore': 'ironsworn', 'party': ['Aela']})
		assert status == 200 and data['adventure']['motore'] == 'ironsworn', data
		adv = data['adventure']['id']
		assert data['adventure']['schede_ironsworn'][0]['nome'] == 'Aela'
		assert len(data['adventure']['storia']) == 2
		assert set(web.safe_characters()) == dnd_before
		calls = len(prompts)
		status, duplicate, _ = request('/api/adventure', a, {'motore': 'ironsworn', 'party': ['aela']})
		assert status == 409 and 'stessi personaggi' in duplicate['error'], duplicate
		assert len(prompts) == calls

		status, data, _ = request('/api/action', a, {'adventure_id': adv, 'action': 'Alzo la torcia'})
		assert status == 200 and len(data['adventure']['storia']) == 4, data
		status, data, _ = request('/api/action', a, {'adventure_id': adv, 'action': '/mossa face_danger edge'})
		assert status == 200 and data['slash'] and 'Face Danger' in data['output'], data
		assert 'ESITO DEL MOTORE' in prompts[-1][0] and 'PERSONAGGI' in prompts[-1][1]
		calls = len(prompts)
		status, data, _ = request('/api/action', a, {'adventure_id': adv, 'action': '/scheda'})
		assert status == 200 and 'Aela' in data['output'] and len(prompts) == calls
		status, data, _ = request('/api/action', a, {'adventure_id': adv, 'action': '/voto formidabile Trovare la spada'})
		assert status == 200, data
		status, data, _ = request('/api/action', a, {'adventure_id': adv, 'action': '/tracce'})
		assert 'Trovare la spada' in data['output'], data
		assert web.adventure_engine(web.safe_adventures()[adv]) == 'ironsworn'
		assert web.safe_adventures()[adv]['stato_dungeon']['ironsworn']['tracce']
		status, data, _ = request('/api/action', a, {'adventure_id': adv, 'action': '/mossa inesistente'})
		assert status == 400, data
		status, data, _ = request('/api/action', a, {'adventure_id': adv, 'action': '/dm Cosa vedo?'})
		assert status == 200 and 'fuori gioco' in prompts[-1][0]
		status, data, _ = request('/api/action', b, {'adventure_id': adv, 'action': '/scheda'})
		assert status == 403

		status, data, _ = request('/api/join', b, {'adventure_id': adv, 'character': 'Aela'})
		assert status == 403, data
		status, data, _ = request('/api/character/delete', a, {'character': 'Aela'})
		assert status == 409, data
		assert web.IRONSWORN_DB.carica('Aela') is not None
		status, data, _ = request('/api/join', b, {'adventure_id': adv, 'character': 'Brenn'})
		assert status == 200 and data['adventure']['party'] == ['Aela', 'Brenn'], data
		status, data, _ = request('/api/action', a, {
			'adventure_id': adv, 'group': True, 'action': 'Cerchiamo un passaggio.'
		})
		assert status == 200, data
		assert prompts[-1][0].startswith('[Gruppo] Cerchiamo un passaggio.'), prompts[-1][0]
		assert 'partecipano all\'azione: Aela.' in prompts[-1][0], prompts[-1][0]
		status, state, _ = request('/api/state', b)
		assert not any(c['nome'] == 'Aela' for c in state['characters']), state
		status, _, _ = request('/api/adventure/character-edit', a, {'adventure_id': adv, 'character': 'Aela', 'operation': 'load'})
		assert status == 400
		status, data, _ = request('/api/character/delete', a, {'character': 'Aela'})
		assert status == 200 and web.safe_adventures()[adv]['party'] == ['Aela', 'Brenn'], data
		assert web.IRONSWORN_DB.carica('Aela') is not None
		dnd_before.remove('Aela')
		status, data, _ = request('/api/action', b, {'adventure_id': adv, 'action': 'Aela: /scheda'})
		assert status == 403
		status, data, _ = request('/api/action', b, {'adventure_id': adv, 'actor': 'Aela', 'action': '/scheda'})
		assert status == 403, data
		status, data, _ = request('/api/action', b, {'adventure_id': adv, 'actor': 'Brenn', 'action': '/scheda'})
		assert status == 200 and 'Brenn' in data['output'], data
		status, data, _ = request('/api/action', b, {'adventure_id': adv, 'action': '/scheda'})
		assert status == 200 and 'Brenn' in data['output'], data
		status, data, _ = request('/api/export', b, {'adventure_id': adv, 'command': '/esporta cronaca'})
		assert status == 400, data
		status, data, _ = request('/api/adventure', a, {'motore': 'ironsworn', 'party': ['Aela'], 'modulo': '__oracolo__'})
		assert status == 200 and data['adventure']['titolo'] == 'Avventura da oracolo', data
		assert 'RISULTATI ORACOLI' in prompts[-1][0] and 'Regione (d100' in prompts[-1][0], prompts[-1][0]
		assert not data['adventure']['modulo_pdf']
		assert set(web.safe_characters()) == dnd_before
		status, state, _ = request('/api/state', a)
		assert any(x['motore'] == 'ironsworn' for x in state['adventures'])

		from concurrent.futures import ThreadPoolExecutor
		web.IRONSWORN_DB.crea(pgmod.crea_personaggio('Eira', STAT, ASSET), alice['id'])
		def start_ironsworn(title, party):
			return request('/api/adventure', a, {'motore': 'ironsworn', 'titolo': title, 'party': party})
		with ThreadPoolExecutor(max_workers=2) as pool:
			first = pool.submit(start_ironsworn, 'Voto del Nord', ['Aela', 'Eira'])
			second = pool.submit(start_ironsworn, '  VOTO  del nord ', ['Eira', 'Aela'])
			assert sorted([first.result()[0], second.result()[0]]) == [200, 409]
		assert start_ironsworn('Voto del Nord', ['Eira'])[0] == 200

		becmi = {'titolo': 'Voto del Nord', 'party': ['Thorin']}
		with web.AUTH_STORE._connect() as conn:
			conn.execute('UPDATE web_character_owners SET character_name = ? WHERE character_name = ?', ('Thorin', 'thorin'))
		status, created, _ = request('/api/adventure', a, becmi)
		assert status == 200
		calls = len(prompts)
		status, reused, _ = request('/api/adventure', a, becmi)
		assert status == 200 and reused['adventure']['id'] == created['adventure']['id']
		assert request('/api/adventure', a, {**becmi, 'titolo': 'Voto  del Nord'})[0] == 409
		assert len(prompts) == calls
	finally:
		server.shutdown()
		thread.join()
		web.DB.chiudi()
"""


class TestIronswornWeb(unittest.TestCase):
	def test_avventura_ironsworn_end_to_end(self):
		with tempfile.TemporaryDirectory() as directory:
			Path(directory, 'utenti_web.json').write_text('{"users": []}', encoding='utf-8')
			env = os.environ.copy()
			env.pop('RENDER', None)
			env.pop('RENDER_SERVICE_ID', None)
			env.update(DND_DATA_DIR=directory, DB_LOCATION='local', WEB_USERNAME='admin',
					   DnD_USER_PASSWORD='Admin-password-123', GEMINI_API_KEY='fake-for-test')
			run = subprocess.run([sys.executable, '-B', '-c', SCENARIO], cwd=Path(__file__).resolve().parents[1],
								 env=env, capture_output=True, text=True, timeout=60)
		self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == '__main__':
	unittest.main()

