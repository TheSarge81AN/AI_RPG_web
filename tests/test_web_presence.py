import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from web_py.web_auth import PRESENCE_TTL_SECONDS, WebAuthStore


SCENARIO = r"""
import hashlib
import json
import threading
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import web_py.web_main as web

owner = web.AUTH_STORE.authenticate('owner', 'Owner-password-123')
player = web.AUTH_STORE.add_user('player', 'Player-password-123')
_, hero = web.game.normalizza_personaggio_json('PresenceOwnerHero', {})
_, visitor = web.game.normalizza_personaggio_json('PresenceVisitorHero', {})
web.DB.salva_personaggio(hero)
web.DB.salva_personaggio(visitor)
web.AUTH_STORE.claim_character(owner['id'], hero['nome'])
web.AUTH_STORE.claim_character(player['id'], visitor['nome'])
for adventure_id in ('online-test', 'no-owner'):
	web.DB.salva_metadati_avventura({
		'id': adventure_id, 'titolo': adventure_id, 'eroe': hero['nome'],
		'party': [hero['nome']], 'storia': []
	})
web.AUTH_STORE.add_adventure_owner(owner['id'], 'online-test')
web.AUTH_STORE.add_member(owner['id'], 'online-test')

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
		_, _, player_cookie = request('/api/login', data={'username': 'player', 'password': 'Player-password-123'})
		status, state, _ = request('/api/state', player_cookie)
		assert status == 200 and not state['adventures'], state['adventures']
		status, response, _ = request('/api/join', player_cookie, {'adventure_id': 'online-test', 'character': visitor['nome']})
		assert status == 409 and 'non è online' in response['error'], response
		_, _, owner_cookie = request('/api/login', data={'username': 'owner', 'password': 'Owner-password-123'})
		_, _, owner_cookie2 = request('/api/login', data={'username': 'owner', 'password': 'Owner-password-123'})
		_, state, _ = request('/api/state', player_cookie)
		assert [a['id'] for a in state['adventures']] == ['online-test'], state['adventures']
		request('/api/logout', owner_cookie, {})
		assert web.AUTH_STORE.is_adventure_owner_online('online-test')
		token = owner_cookie2.split('=', 1)[1]
		token_hash = hashlib.sha256(token.encode()).hexdigest()
		with web.AUTH_STORE._connect() as conn:
			conn.execute('UPDATE web_sessions SET last_seen_at = ? WHERE token_hash = ?',
						 (int(time.time()) - web.web_auth.PRESENCE_TTL_SECONDS, token_hash))
		_, state, _ = request('/api/state', player_cookie)
		assert not state['adventures'], state['adventures']
		status, response, _ = request('/api/join', player_cookie, {'adventure_id': 'online-test', 'character': visitor['nome']})
		assert status == 409 and 'non è online' in response['error'], response
		status, _, _ = request('/api/presence', owner_cookie2, {})
		assert status == 200
		status, response, _ = request('/api/join', player_cookie, {'adventure_id': 'online-test', 'character': visitor['nome']})
		assert status == 200 and response['ok'], response
		_, state, _ = request('/api/state', player_cookie)
		assert state['adventures'][0]['online_member_count'] == 2, state
		_, heartbeat, _ = request('/api/presence', player_cookie, {})
		assert heartbeat['presence_revision'] == state['presence_revision']
		web.DB.aggiungi_messaggio('online-test', 'model', 'Siete al faro.')
		_, state, _ = request('/api/state', player_cookie)
		poll_url = '/api/state?revision=' + state['revision']
		statements = []
		web.DB.conn._raw.set_trace_callback(statements.append)
		try:
			status, unchanged, _ = request(poll_url, player_cookie)
		finally:
			web.DB.conn._raw.set_trace_callback(None)
		assert any("SELECT id FROM messaggi_storia WHERE avventura_id = a.id ORDER BY id DESC LIMIT 1"
				   in sql for sql in statements), statements
		assert not any('SELECT m.id, m.ruolo, m.testo' in sql for sql in statements), statements
		assert sum('AS ultimo_id' in sql for sql in statements) == 1, statements
		assert not any('modulo_testo' in sql or 'SELECT * FROM avventure' in sql for sql in statements), statements
		assert sum('FROM inventario' in sql for sql in statements) == 1, statements
		assert sum('FROM incantesimi_appresi' in sql for sql in statements) == 1, statements
		assert sum('FROM personaggi_ironsworn' in sql for sql in statements) == 1, statements
		assert sum('FROM diario_note' in sql for sql in statements) == 1, statements

		assert status == 200 and unchanged == {'unchanged': True}, unchanged
		status, _, _ = request(poll_url)
		assert status == 401, status

		visitor['equip'].append('Lanterna del faro')
		web.DB.salva_personaggio(visitor)
		status, changed, _ = request(poll_url, player_cookie)
		assert status == 200 and changed['revision'] != state['revision'], changed
		assert changed['presence_revision'] == state['presence_revision']
		assert changed['adventures'][0]['revision'] != state['adventures'][0]['revision']
		assert changed['adventures'][0]['storia'] == state['adventures'][0]['storia']
		assert 'Lanterna del faro' in changed['owned_characters'][0]['inventario']
		_, owner_state, _ = request('/api/state', owner_cookie2)
		assert all('Lanterna del faro' not in sheet['inventario'] for sheet in owner_state['owned_characters'])

		web.DB.aggiungi_messaggio('online-test', 'user', 'Ci avviciniamo.')
		web.DB.aggiungi_messaggio('online-test', 'model', 'Si accende una lanterna.')
		statements.clear()
		web.DB.conn._raw.set_trace_callback(statements.append)
		try:
			status, narrated, _ = request('/api/state?revision=' + changed['revision'], player_cookie)
		finally:
			web.DB.conn._raw.set_trace_callback(None)
		assert status == 200 and narrated['revision'] != changed['revision']
		assert [m['text'] for m in narrated['adventures'][0]['storia']] == [
			'Siete al faro.', 'Ci avviciniamo.', 'Si accende una lanterna.',
		]
		story_reads = [sql for sql in statements if 'SELECT m.id, m.ruolo, m.testo' in sql]
		assert len(story_reads) == 1 and 'm.id >' in story_reads[0], story_reads
		with web.DB.conn:
			web.DB.conn.execute("UPDATE messaggi_storia SET testo = ? WHERE avventura_id = ? AND testo = ?",
				('Siete al molo.', 'online-test', 'Siete al faro.'))
		status, edited, _ = request('/api/state?revision=' + narrated['revision'], player_cookie)
		assert status == 200 and edited['adventures'][0]['storia'][0]['text'] == 'Siete al molo.'
		assert edited['adventures'][0]['revision'] != narrated['adventures'][0]['revision']
		web.DB.rimuovi_ultimo_messaggio('online-test')
		status, shortened, _ = request('/api/state?revision=' + edited['revision'], player_cookie)
		assert status == 200 and shortened['adventures'][0]['storia'][-1]['text'] == 'Ci avviciniamo.'
		with web.DB.conn:
			web.DB.conn.execute("UPDATE messaggi_storia SET testo = ? WHERE avventura_id = ? AND testo = ?",
				('Siete al porto.', 'online-test', 'Siete al molo.'))
			web.DB.aggiungi_messaggio('online-test', 'model', 'Una barca salpa.', commit=False)
		status, mixed, _ = request('/api/state?revision=' + shortened['revision'], player_cookie)
		assert status == 200 and [m['text'] for m in mixed['adventures'][0]['storia']] == [
			'Siete al porto.', 'Ci avviciniamo.', 'Una barca salpa.',
		]


		request('/api/logout', owner_cookie2, {})
		_, heartbeat, _ = request('/api/presence', player_cookie, {})
		assert heartbeat['presence_revision'] != state['presence_revision']
		_, state, _ = request('/api/state', player_cookie)
		assert not state['adventures'], state['adventures']
		status, _, _ = request('/api/presence', owner_cookie2, {})
		assert status == 401

		_, _, idle_cookie = request('/api/login', data={'username': 'owner', 'password': 'Owner-password-123'})
		idle_hash = hashlib.sha256(idle_cookie.split('=', 1)[1].encode()).hexdigest()
		def set_last_heartbeat(seconds_ago):
			timestamp = int(time.time()) - seconds_ago
			with web.AUTH_STORE._connect() as conn:
				conn.execute('UPDATE web_sessions SET last_seen_at = ? WHERE token_hash = ?', (timestamp, idle_hash))
			return timestamp
		before_heartbeat = set_last_heartbeat(web.web_auth.SESSION_IDLE_SECONDS - 5)
		assert request('/api/session', idle_cookie)[1]['authenticated']
		assert request('/api/presence', idle_cookie, {})[0] == 200
		with web.AUTH_STORE._connect() as conn:
			row = conn.execute('SELECT last_seen_at FROM web_sessions WHERE token_hash = ?', (idle_hash,)).fetchone()
			assert row['last_seen_at'] > before_heartbeat
		set_last_heartbeat(web.web_auth.SESSION_IDLE_SECONDS)
		assert request('/api/presence', idle_cookie, {})[0] == 401
		assert request('/api/session', idle_cookie)[1] == {'authenticated': False, 'user': None}
		assert request('/api/state', idle_cookie)[0] == 401
	finally:
		server.shutdown()
		thread.join()
		web.DB.chiudi()
"""


class TestWebPresence(unittest.TestCase):
	def test_existing_sessions_migrate_as_offline(self):
		with tempfile.TemporaryDirectory() as directory:
			path = os.path.join(directory, 'test.db')
			with closing(sqlite3.connect(path)) as conn:
				conn.execute('CREATE TABLE web_sessions (token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires_at INTEGER NOT NULL)')
				conn.execute('INSERT INTO web_sessions VALUES (?, ?, ?)', ('legacy', 1, 9999999999))
				conn.commit()
			store = WebAuthStore(path, os.path.join(directory, 'users.json'))
			with store._connect() as conn:
				row = conn.execute('SELECT last_seen_at FROM web_sessions WHERE token_hash = ?', ('legacy',)).fetchone()
			self.assertEqual(row['last_seen_at'], 0)
			self.assertEqual(PRESENCE_TTL_SECONDS, 90)

	def test_visibility_and_join_require_online_owner(self):
		with tempfile.TemporaryDirectory() as directory:
			Path(directory, 'utenti_web.json').write_text('{"users": []}', encoding='utf-8')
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

