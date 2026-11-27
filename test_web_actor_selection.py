import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCENARIO = r"""
import copy
import json
import threading
from urllib.request import Request, urlopen
from unittest.mock import patch
import dnd_web as web

web.AUTH_STORE.configure_admin('tester', 'Password-test-123')
gemini_calls = []
def fake_gemini(history, *args, **kwargs):
	gemini_calls.append(copy.deepcopy(history))
	return 'La scena prosegue.'

with patch.object(web.game, 'chiama_gemini', fake_gemini), web.ThreadingHTTPServer(('127.0.0.1', 0), web.WebHandler) as server:
	thread = threading.Thread(target=server.serve_forever, daemon=True)
	thread.start()
	cookie = ''
	def post(path, payload):
		global cookie
		request = Request(f'http://127.0.0.1:{server.server_port}{path}', json.dumps(payload).encode(),
						  {'Content-Type': 'application/json', 'Cookie': cookie})
		with urlopen(request, timeout=5) as response:
			cookie = response.headers.get('Set-Cookie', '').split(';')[0] or cookie
			return json.load(response)
	try:
		post('/api/login', {'username': 'tester', 'password': 'Password-test-123'})
		classes = {value['classe'].casefold(): key for key, value in web.game.CLASSI_BASE.items()}
		post('/api/character', {'nome': 'Elara', 'classe': classes['mago'], 'razza': 'Umano'})
		post('/api/character', {'nome': 'Dorian', 'classe': classes['guerriero'], 'razza': 'Umano'})
		adventure = post('/api/adventure', {
			'titolo': 'Test selezione attore', 'party': ['Dorian', 'Elara'],
			'modalita': 'interattiva', 'regole_aggiuntive': []
		})['adventure']
		action_calls_before = len(gemini_calls)
		result = post('/api/action', {
			'adventure_id': adventure['id'], 'action': 'Elara: esamino la porta.'
		})
		submitted = gemini_calls[-1][-1]['parts'][0]['text']
		assert '[Elara] esamino la porta.' in submitted, submitted
		assert '[Dorian] Elara:' not in submitted, submitted
		assert len(gemini_calls) == action_calls_before + 1
		user_id = web.AUTH_STORE.get_user(cookie.split('=', 1)[1])['id']
		assert web.AUTH_STORE.member_character(user_id, adventure['id']) == 'Dorian'
		print('ACTOR_RESULT=' + json.dumps({'slash': result.get('slash'), 'actor': 'Elara', 'active_character_unchanged': True}))
	finally:
		server.shutdown()
		thread.join()
		web.DB.chiudi()
"""


class TestWebActorSelection(unittest.TestCase):
	def test_prefixed_action_uses_named_party_character(self):
		with tempfile.TemporaryDirectory() as directory:
			env = os.environ.copy()
			env.pop('RENDER', None)
			env.pop('RENDER_SERVICE_ID', None)
			env.update(
				DND_DATA_DIR=directory,
				DB_LOCATION='local',
				GEMINI_API_KEY='fake-for-test',
				WEB_USERNAME='tester',
				DnD_USER_PASSWORD='Password-test-123',
			)
			run = subprocess.run(
				[sys.executable, '-B', '-c', SCENARIO],
				cwd=Path(__file__).resolve().parent,
				env=env,
				capture_output=True,
				text=True,
				timeout=30,
			)
		self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
		result_line = next(line for line in run.stdout.splitlines() if line.startswith('ACTOR_RESULT='))
		result = json.loads(result_line.split('=', 1)[1])
		self.assertEqual(result, {'slash': None, 'actor': 'Elara', 'active_character_unchanged': True})


if __name__ == '__main__':
	unittest.main()
