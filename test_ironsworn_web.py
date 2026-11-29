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
import dnd_web as web
import ironsworn_personaggio as pgmod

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
		status, data, _ = request('/api/adventure', a, {'motore': 'ironsworn', 'party': ['Brenn']})
		assert status == 403, data
		status, data, _ = request('/api/adventure', a, {'motore': 'ironsworn', 'party': ['Aela']})
		assert status == 200 and data['adventure']['motore'] == 'ironsworn', data
		adv = data['adventure']['id']
		assert data['adventure']['schede_ironsworn'][0]['nome'] == 'Aela'
		assert len(data['adventure']['storia']) == 2
		assert set(web.safe_characters()) == dnd_before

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
		status, data, _ = request('/api/join', b, {'adventure_id': adv, 'character': 'Brenn'})
		assert status == 200 and data['adventure']['party'] == ['Aela', 'Brenn'], data
		status, data, _ = request('/api/action', b, {'adventure_id': adv, 'action': 'Aela: /scheda'})
		assert status == 403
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
			run = subprocess.run([sys.executable, '-B', '-c', SCENARIO], cwd=Path(__file__).resolve().parent,
								 env=env, capture_output=True, text=True, timeout=60)
		self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == '__main__':
	unittest.main()
