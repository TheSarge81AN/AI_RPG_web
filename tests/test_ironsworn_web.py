import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCENARIO = r"""
import json
import threading
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import web_py.web_main as web
from IRONSWORN import ironsworn_personaggio as pgmod
from rpg_core import CONFERMA_RIASSUNTO

STAT = {"edge": 3, "heart": 2, "iron": 2, "shadow": 1, "wits": 1}
ASSET = ["path/alchemist", "combat_talent/archer", "companion/hound"]
prompts = []
regie = []
recap_requests = []
continuity_checks = []
automatic_recap = "La memoria della cronaca conserva le piste già scoperte."

def fake_gemini(storia, key, system_prompt, pdf_path=None, desc_attesa="", **options):
	if desc_attesa == "sta pianificando l’arco narrativo":
		regie.append(json.loads(storia[-1]["parts"][0]["text"]))
		return json.dumps({"fase":"Ricerca", "conflitto":"Il furto", "segreti":["Verità privata ASIA"],
			"sviluppi":[{"se":"Cerca il ladro","allora":"Incontra la guardia"},{"se":"Parte","allora":"Cambia la pista"}],
			"scena":{"tensione":"Alba imminente","spunto":"Passi sulla ghiaia","indizi":[]}})
	if desc_attesa == "sta aggiornando il riassunto narrativo":
		recap_requests.append(json.loads(storia[-1]["parts"][0]["text"]))
		assert options["temperature"] == 0.2
		return automatic_recap
	prompts.append((storia[-1]["parts"][0]["text"], system_prompt))
	action = storia[-1]["parts"][0]["text"]
	if "Verifica continuità alla rocca" in action:
		continuity_checks.append(web.game.prepara_storia_gemini(storia, options["righe_coperte"]))
	if action == "[Aela] Studio la Costa.":
		return "Scorgi le luci del porto. Vuoi tentare l’arrivo?"
	if action == "[Aela] Ho già giurato di recuperare la mappa.":
		assert "giurato esplicitamente" in system_prompt
		return "Registriamo il voto?\n[AZIONE PROPOSTA: /traccia voto pericoloso Recuperare la mappa]"
	if action == "[Aela] Scopro il covo dei ladri.":
		track = next(line for line in system_prompt.splitlines() if "giuramento · Recuperare la mappa" in line)
		return "Hai una pista decisiva. Segniamo il progresso?\n[AZIONE PROPOSTA: /segna " + track.split()[0] + "]"
	response = "Il vento freddo soffia sulle Terre del Ferro."
	if "come dotazione iniziale" in system_prompt and "Aela" in storia[-1]["parts"][0]["text"]:
		response += '\n[MEMORIA] {"mondo":{"luogo":"Ponte di Skerry","presenti":["Mara"]},"png":{"Mara":{"ruolo":"alleata","segreti":"Custodisce il corno"}}}'
		response += "\nAela parte con un arco.\n[ESITO DM: OGGETTO|Aela|Arco]"
	if storia[-1]["parts"][0]["text"] == "[Aela] Raccolgo la spada dal cadavere":
		response += ("\nAela raccoglie la spada.\n[ESITO DM: OGGETTO|Aela|Spada]"
			"\n[ESITO DM: OGGETTO|aela|arco]\n[ESITO DM: OGGETTO|Brenn|Pugnale]")
	if "fuori gioco" in storia[-1]["parts"][0]["text"]:
		response += "\n[ESITO DM: OGGETTO|Aela|Scudo]"
	if "adattando mossa e statistica" in system_prompt:
		response += "\n[AZIONE PROPOSTA: /mossa face_danger edge]"
	elif "SCELTE DEL GIOCATORE BECMI" in system_prompt:
		response += '\n[MEMORIA] {"mondo":{"luogo":"Rocca"},"luoghi":{"Rocca":{"controllo":"Sentinelle"}},"fazioni":{"Sentinelle":{"stato":"attiva"}}}'
		response += "\n[SCELTA GIOCATORE: Controllo la porta.]\n[SCELTA GIOCATORE: Esploro il cortile.]"
	return response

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
		assert 'Aela parte con un arco.' in data['adventure']['storia'][-1]['text']
		assert '[MEMORIA]' not in str(data['adventure']['storia'])
		assert len(regie) == 1 and 'Passi sulla ghiaia' in prompts[-1][1]
		assert 'Verità privata ASIA' not in str(data) + str(prompts[-1])
		assert 'Verità privata ASIA' in str(web.safe_adventures()[adv]['stato_dungeon']['asia_regia'])
		assert 'Verità privata ASIA' not in str(request('/api/state', a)[1])
		assert 'Ponte di Skerry' in request('/api/action', a, {'adventure_id': adv, 'action': '/memoria'})[1]['output']
		assert 'Ponte di Skerry' not in request('/api/action', a, {'adventure_id': 'legacy', 'action': '/memoria'})[1]['output']
		_, _, admin = request('/api/login', data={'username': 'admin', 'password': 'Admin-password-123'})
		settings = {'provider':'openai', 'model':'gpt-4.1-mini', 'api_key':'secret-example-1234'}
		assert request('/api/admin/api-key', a, settings)[0] == 403
		status, result, _ = request('/api/admin/api-key', admin, settings)
		assert status == 200 and result['api_key']['active'] == 'openai', result
		assert settings['api_key'] not in str(result)
		assert web.api_key_active().provider == 'openai'
		assert web.IRONSWORN_DB.carica('Aela')['inventario'] == ['Arco']
		assert set(web.safe_characters()) == dnd_before
		calls = len(prompts)
		status, duplicate, _ = request('/api/adventure', a, {'motore': 'ironsworn', 'party': ['aela']})
		assert status == 409 and 'stessi personaggi' in duplicate['error'], duplicate
		assert len(prompts) == calls

		status, data, _ = request('/api/action', a, {'adventure_id': adv, 'action': 'Raccolgo la spada dal cadavere'})
		assert status == 200 and len(data['adventure']['storia']) == 4, data
		message = data['adventure']['storia'][-1]
		assert '/mossa' not in message['text'] and message['suggestion']['label'] == 'Affronta un Pericolo', message
		assert 'Aela raccoglie la spada.' in message['text'] and 'ESITO DM' not in message['text'], message
		assert 'Ponte di Skerry' in prompts[-1][1] and 'Custodisce il corno' in prompts[-1][1]
		assert 'Custodisce il corno' not in str(data['adventure'])
		assert 'Custodisce il corno' not in request('/api/action', a, {'adventure_id':adv, 'action':'/memoria'})[1]['output']
		assert request('/api/admin/api-key', admin, {'provider':'gemini'})[0] == 200
		assert web.api_key_active().provider == 'gemini'
		assert 'Arco' in prompts[-1][1]
		assert web.IRONSWORN_DB.carica('Aela')['inventario'] == ['Arco', 'Spada']
		assert not web.IRONSWORN_DB.carica('Brenn').get('inventario')
		status, state, _ = request('/api/state', a)
		assert status == 200 and state['ironsworn']['characters'][0]['inventario'] == ['Arco', 'Spada'], state
		suggestion = message['suggestion']
		move = {'adventure_id': adv, 'action': suggestion['action'], 'suggestion_id': suggestion['id']}
		assert request('/api/action', a, {**move, 'action': '/mossa gather_information wits'})[0] == 409
		status, data, _ = request('/api/action', a, move)
		if data.get('danger_choice'):
			choice = data['danger_choice']
			option = 'slancio' if choice['command'] == '/costopericolo' else 'ovvio'
			status, data, _ = request('/api/action', a, {
				'adventure_id': adv, 'action': f"{choice['command']} {option} {choice['id']}",
			})
		assert status == 200 and data['slash'] and 'Affronta un Pericolo' in data['output'], data
		assert request('/api/action', a, move)[0] == 409
		assert 'ESITO DEL MOTORE' in prompts[-1][0] and 'PERSONAGGI' in prompts[-1][1]
		calls = len(prompts)
		status, data, _ = request('/api/action', a, {'adventure_id': adv, 'action': '/scheda'})
		assert status == 200 and 'Aela' in data['output'] and len(prompts) == calls
		status, data, _ = request('/api/action', a, {'adventure_id': adv, 'action': '/giuramento spaventoso Trovare la spada'})
		assert status == 200, data
		if choice := data.get('danger_choice'):
			assert request('/api/action', a, {'adventure_id': adv, 'action': f"/sceltamossa continua {choice['id']}"} )[0] == 200
		status, data, _ = request('/api/action', a, {'adventure_id': adv, 'action': '/tracce'})
		assert 'Trovare la spada' in data['output'], data
		assert web.adventure_engine(web.safe_adventures()[adv]) == 'ironsworn'
		assert web.safe_adventures()[adv]['stato_dungeon']['ironsworn']['tracce']
		status, data, _ = request('/api/action', a, {'adventure_id': adv, 'action': '/mossa inesistente'})
		assert status == 400, data
		status, data, _ = request('/api/action', a, {'adventure_id': adv, 'action': '/dm Cosa vedo?'})
		assert status == 200 and 'fuori gioco' in prompts[-1][0]
		assert '/mossa Soggiorna cuore' in prompts[-1][1]
		status, data, _ = request('/api/action', a, {'adventure_id': adv, 'action': '/allevia'})
		assert status == 400 and '/mossa Soggiorna cuore' in data['error'], data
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
		edit = {'adventure_id': adv, 'character': 'Aela', 'operation': 'load'}
		assert request('/api/adventure/character-edit', b, edit)[0] == 403
		status, data, _ = request('/api/adventure/character-edit', a, edit)
		assert status == 200 and data['engine'] == 'ironsworn' and data['values']['inventario'] == ['Arco', 'Spada'], data
		save = {**edit, 'operation': 'save', 'baseline': data['values']}
		assert request('/api/adventure/character-edit', a, {**save, 'changes': {'health': 6}})[0] == 400
		assert request('/api/adventure/character-edit', a, {**save, 'changes': {'health': 4, 'inventario': ['Lanterna']}})[0] == 200
		assert request('/api/adventure/character-edit', a, {**save, 'changes': {'health': 3}})[0] == 409
		assert web.IRONSWORN_DB.carica('Aela')['inventario'] == ['Lanterna']
		assert 'inventario' not in web.DB.carica_tutti_personaggi()['Aela']
		calls = len(prompts)
		for command in ('/inventario', '/zaino'):
			status, data, _ = request('/api/action', a, {'adventure_id': adv, 'action': command, 'actor': 'Aela'})
			assert status == 200 and data['slash'] and 'Inventario — Aela\n• Lanterna' == data['output'], data
		status, data, _ = request('/api/action', b, {'adventure_id': adv, 'action': 'Aela: /zaino'})
		assert status == 403
		status, data, _ = request('/api/action', b, {'adventure_id': adv, 'action': '/inventario'})
		assert status == 200 and data['output'] == 'Inventario — Brenn\nInventario vuoto.', data
		assert len(prompts) == calls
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
		from pathlib import Path
		import tempfile
		with tempfile.TemporaryDirectory() as folder, patch.dict(web.ironsworn_fork.CARTELLE_MODULI, {'ironsworn': folder}):
			payload = {'motore':'ironsworn', 'party':['Aela'], 'modulo':'Il guado.pdf'}
			calls_before = len(prompts)
			assert request('/api/adventure', a, payload)[0] == 400
			assert len(prompts) == calls_before
			Path(folder, 'Il guado.pdf').write_bytes(b'test')
			with patch.object(web.game, 'prepara_contenuto_modulo', return_value=('La grotta sotto il guado', None)):
				status, created_pdf, _ = request('/api/adventure', a, payload)
			assert status == 200 and 'La grotta sotto il guado' in prompts[-1][1], created_pdf
			assert regie[-1]['modulo'] == 'La grotta sotto il guado'
			assert 'La grotta sotto il guado' not in str(created_pdf)
			status, _, _ = request('/api/action', a, {'adventure_id':created_pdf['adventure']['id'], 'action':'Esploro.'})
			assert status == 200 and 'La grotta sotto il guado' in prompts[-1][1]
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
		created_adventure = created['adventure']
		suggestion, alternate = created_adventure['becmi_choices']
		assert created_adventure['storia'][-1]['text'].endswith('del Ferro.')
		assert suggestion['action'] == 'Controllo la porta.'
		assert alternate['action'] == 'Esploro il cortile.'
		assert request('/api/action', a, {'adventure_id': created_adventure['id'], 'action': suggestion['action'],
			'suggestion_id': suggestion['id']})[0] == 200

		assert 'Sentinelle' in prompts[-1][1] and 'Custodisce il corno' not in prompts[-1][1]
		assert 'Sentinelle' in request('/api/action', a, {'adventure_id':created_adventure['id'], 'action':'/memoria'})[1]['output']

		def proposed_track(action):
			status, data, _ = request('/api/action', a, {'adventure_id': adv, 'actor': 'Aela', 'action': action})
			assert status == 200, data
			message = data['adventure']['storia'][-1]
			assert 'AZIONE PROPOSTA' not in message['text'], message
			proposal = message['suggestion']
			return {'adventure_id': adv, 'actor': 'Aela', 'action': proposal['action'],
				'suggestion_id': proposal['id']}

		proposal = proposed_track('Ho già giurato di recuperare la mappa.')
		def map_track():
			return next((t for t in web.safe_adventures()[adv]['stato_dungeon']['ironsworn']['tracce']
				if t['nome'] == 'Recuperare la mappa'), None)
		assert map_track() is None
		assert request('/api/action', a, proposal)[0] == 200
		assert map_track()['tacche'] == 0
		assert request('/api/action', a, proposal)[0] == 409
		proposal = proposed_track('Scopro il covo dei ladri.')
		assert map_track()['tacche'] == 0
		assert request('/api/action', b, {**proposal, 'actor': 'Brenn'})[0] == 403
		status, data, _ = request('/api/action', a, proposal)
		assert status == 200 and data['progress_marked']
		confirmation = 'Progresso registrato: giuramento · Recuperare la mappa (Pericoloso) 2/10'
		assert data['output'] == confirmation and data['adventure']['storia'][-1]['text'] == confirmation
		assert map_track()['tacche'] == 8
		assert request('/api/action', a, proposal)[0] == 409
		web.DB.aggiungi_messaggio(adv, 'model', "5fa3f6a5 · voto · Recuperare la mappa (Pericoloso) 2/10")
		_, state, _ = request('/api/state', a)
		loaded = next(adventure for adventure in state['adventures'] if adventure['id'] == adv)
		assert loaded['storia'][-1]['text'] == confirmation

		status, manual_game, _ = request('/api/adventure', a, {
			'motore': 'ironsworn', 'titolo': 'Tiri manuali', 'party': ['Aela'], 'modalita': 'interattiva'
		})
		assert status == 200 and manual_game['adventure']['modalita'] == 'interattiva', manual_game
		manual_id = manual_game['adventure']['id']
		def manual(action, roll=None, values=None):
			payload = {'adventure_id': manual_id, 'action': action}
			if roll:
				payload['manual_roll'] = {'id': roll['id'], 'values': values}
			return request('/api/action', a, payload)[:2]
		calls = len(prompts)
		status, menu = manual('/mosse')
		assert status == 200 and menu['track_actor'] == 'Aela'
		moves = {row['name']: row for row in menu['moves']}
		assert moves['Sopporta il Danno']['command'] == '/danno'
		assert moves['Adempi al Tuo Giuramento']['command'] == '/tracce'
		assert moves['Fai un Giuramento di Ferro']['command'] == '/giuramento'
		assert 'Scatto' in moves['Affronta un Pericolo']['choices']
		action = 'Aela: /mossa face_danger edge'
		status, data = manual(action)
		roll = data['roll_required']
		assert status == 200 and roll['faces'] == [6, 10, 10] and roll['actor'] == 'Aela', data
		assert len(prompts) == calls and len(web.safe_adventures()[manual_id]['storia']) == 2
		assert manual(action, roll, [7, 4, 8])[0] == 400
		assert len(prompts) == calls
		status, data = manual(action, roll, [6, 4, 8])
		assert status == 200 and 'punteggio 9 contro dadi sfida 4 e 8' in data['output'], data
		assert manual(action, roll, [6, 4, 8])[0] == 409
		status, data = manual('/traccia viaggio problematico Costa')
		assert status == 200, data
		assert manual('/segna Costa 4')[0] == 200
		coast = manual('/tracce')[1]['progress_tracks'][0]
		assert coast['progress'] == 10 and coast['can_complete'] and not coast['can_mark']
		assert manual('/completa Costa fulfill_your_vow')[0] == 400
		xp_before_arrival = web.IRONSWORN_DB.carica('Aela')['xp_guadagnata']
		status, data = manual('Studio la Costa.')
		proposal = data['adventure']['storia'][-1]['suggestion']
		assert proposal['progress'] == 10 and proposal['action'] == '/completa ' + coast['id']
		arrival = {'adventure_id':manual_id, 'action':proposal['action'], 'actor':'Aela', 'suggestion_id':proposal['id']}
		assert request('/api/action', a, dict(arrival, action='Altro'))[0] == 409
		status, data = request('/api/action', a, arrival)[:2]
		roll = data['roll_required']
		assert status == 200 and roll['faces'] == [10, 10], data
		arrival['manual_roll'] = {'id':roll['id'], 'values':[1, 2]}
		status, data = request('/api/action', a, arrival)[:2]
		assert web.safe_adventures()[manual_id]['stato_dungeon']['memoria_narrativa']['mondo']['luogo'] == 'Costa'
		assert request('/api/action', a, arrival)[0] == 409
		assert status == 200 and 'contro dadi sfida 1 e 2' in data['output'] and 'd6' not in data['output'], data
		assert manual(f"/sceltamossa slancio {data['danger_choice']['id']}")[0] == 200
		assert web.IRONSWORN_DB.carica('Aela')['xp_guadagnata'] == xp_before_arrival
		hero = web.IRONSWORN_DB.carica('Aela')
		original_momentum = hero['slancio']
		hero['slancio'] = 1
		web.IRONSWORN_DB.salva(hero)
		action = '/mossa combat/enter_the_fray wits'
		roll = manual(action)[1]['roll_required']
		status, data = manual(action, roll, [6, 4, 3])
		assert status == 200 and 'Slancio +2 → 3' in data['output'], data
		assert data['adventure']['schede_ironsworn'][0]['slancio'] == 3
		assert manual(action, roll, [6, 4, 3])[0] == 409
		hero = web.IRONSWORN_DB.carica('Aela')
		assert hero['slancio'] == 3
		assert manual('/mossa combat/clash iron')[0] == 400
		action = '/mossa colpisci arco'
		roll = manual(action)[1]['roll_required']
		assert manual(action, roll, [4, 1, 10])[0] == 200
		assert manual(action)[0] == 400
		for action, dice, expected_options, bonus in (
			('/mossa combat/clash iron', [5, 1, 4], {'slancio', 'danno'}, 1),
			('/mossa combat/enter_the_fray wits', [5, 1, 8], {'slancio', 'iniziativa'}, 2),
		):
			roll = manual(action)[1]['roll_required']
			calls = len(prompts)
			status, data = manual(action, roll, dice)
			assert status == 200 and len(prompts) == calls, data
			choice = data['danger_choice']
			assert choice['command'] == '/sceltacombattimento'
			assert {option['value'] for option in choice['options']} == expected_options
			assert manual('/sceltacombattimento')[1]['danger_choice'] == choice
			assert manual('Proseguo subito.')[0] == 409
			assert len(prompts) == calls and web.IRONSWORN_DB.carica('Aela')['slancio'] == hero['slancio']
			command = f"/sceltacombattimento slancio {choice['id']}"
			status, data = manual(command)
			assert status == 200 and data['choice_resolved'], data
			assert len(prompts) == calls + 1 and f'Ottieni +{bonus} Slancio' in prompts[-1][0]
			assert manual(command)[0] == 400
			after_choice = web.IRONSWORN_DB.carica('Aela')
			assert after_choice['slancio'] == hero['slancio'] + bonus
			hero = after_choice
		archer = next(asset for asset in hero['asset'] if asset['id'] == 'combat_talent/archer')
		archer['abilita'][1] = True
		hero['slancio'] = 9
		web.IRONSWORN_DB.salva(hero)
		supply = hero['indicatori']['supply']
		action = '/mossa colpisci arciere'
		sheet_result = manual('/scheda')[1]['adventure']['schede_ironsworn'][0]
		groups = {group['label']: group['options'] for group in sheet_result['comandi_combattimento']}
		assert sheet_result['iniziativa'] == 'nemico'
		assert [item['command'] for item in groups['Attacco normale con l’arco']] == ['/mossa scontrati arco']
		raffica = groups['Raffica di Arciere (1 Provvista)']
		assert [item['command'] for item in raffica] == ['/mossa scontrati arciere']
		assert 'Il nemico ha l’iniziativa' in raffica[0]['label']
		action = raffica[0]['command']
		assert 'Raffica di Arciere' in sheet_result['abilita_sbloccate']
		calls = len(prompts)
		roll = manual(action)[1]['roll_required']
		status, data = manual(action, roll, [1, 10, 8])
		assert status == 200 and 'momentum_choice' not in data, data
		reroll = data['reroll_choice']
		assert reroll['dice'] == [1, 10, 8]
		assert manual('/ritiroarciere')[1]['reroll_choice'] == reroll
		state = request('/api/state', a)[1]
		manual_adventure = next(adventure for adventure in state['adventures'] if adventure['id'] == manual_id)
		assert manual_adventure['danger_resumptions'] == [{'actor': 'Aela', 'command': '/ritiroarciere'}]
		assert manual('/slancio brucia')[0] == 400
		assert manual('Proseguo subito.')[0] == 409
		action = f"/ritiroarciere 2 {reroll['id']}"
		roll = manual(action)[1]['roll_required']
		assert roll['faces'] == [10] and roll['positions'] == [1]
		status, data = manual(action, roll, [5])
		assert status == 200 and 'dadi sfida 5 e 8' in data['output'], data
		assert len(prompts) == calls
		assert manual(action)[0] == 400
		status, data = manual('/slancio brucia ' + data['momentum_choice'])
		assert status == 200 and 'Arciere: infliggi +2 danni' in data['output'], data
		assert data['danger_choice']['command'] == '/sceltacombattimento'
		assert manual(f"/sceltacombattimento danno {data['danger_choice']['id']}")[0] == 200
		sheet_result = manual('/scheda')[1]['adventure']['schede_ironsworn'][0]
		assert sheet_result['iniziativa'] == 'personaggio'
		assert [item['command'] for group in sheet_result['comandi_combattimento'] for item in group['options']] == [
			'/mossa colpisci arco',
		]
		assert len(prompts) == calls + 1 and 'Arciere: infliggi +2 danni' in prompts[-1][0]
		hero = web.IRONSWORN_DB.carica('Aela')
		assert hero['indicatori']['supply'] == supply - 1 and hero['slancio'] == 3
		assert manual('/mossa scontrati arciere')[0] == 400
		action = '/mossa entra nella mischia ingegno'
		roll = manual(action)[1]['roll_required']
		assert manual(action, roll, [6, 1, 2])[0] == 200
		sheet_result = manual('/scheda')[1]['adventure']['schede_ironsworn'][0]
		assert [item['command'] for group in sheet_result['comandi_combattimento'] for item in group['options']] == [
			'/mossa colpisci arco', '/mossa colpisci arciere',
		]
		assert 'roll_required' in manual('/mossa colpisci arciere')[1]
		hero = web.IRONSWORN_DB.carica('Aela')
		hero['slancio'] = 9
		web.IRONSWORN_DB.salva(hero)
		calls = len(prompts)
		status, data = manual('/mossa face_danger wits')
		status, data = manual('/mossa face_danger wits', data['roll_required'], [1, 5, 8])
		assert status == 200 and 'Fallimento' in data['output'], data
		assert len(prompts) == calls and web.IRONSWORN_DB.carica('Aela')['slancio'] == 9
		assert manual('Proseguo subito.')[0] == 409
		momentum = '/slancio brucia ' + data['momentum_choice']
		status, data = manual(momentum)
		assert status == 200 and 'd6 1' in data['output'] and 'Successo forte' in data['output'], data
		assert 'punteggio 2 contro dadi sfida 5 e 8 (annullati dallo Slancio: 5, 8)' in data['output'], data
		assert len(prompts) == calls + 1 and 'Successo forte' in prompts[-1][0]
		assert web.IRONSWORN_DB.carica('Aela')['slancio'] == 3
		assert manual(momentum)[0] == 400
		hero = web.IRONSWORN_DB.carica('Aela')
		hero['slancio'] = 9
		web.IRONSWORN_DB.salva(hero)
		_, data = manual('/mossa face_danger wits')
		_, data = manual('/mossa face_danger wits', data['roll_required'], [1, 5, 8])
		calls = len(prompts)
		status, data = manual('/slancio mantieni ' + data['momentum_choice'])
		assert status == 200 and 'Fallimento' in data['output'], data
		assert len(prompts) == calls
		assert manual(f"/sceltamossa ovvio {data['danger_choice']['id']}")[0] == 200
		assert len(prompts) == calls + 1 and web.IRONSWORN_DB.carica('Aela')['slancio'] == 9
		hero = web.IRONSWORN_DB.carica('Aela')
		hero['slancio'] = -6
		before_supply = hero['indicatori']['supply']
		web.IRONSWORN_DB.salva(hero)
		action = '/mossa face_danger iron'
		_, data = manual(action)
		_, data = manual(action, data['roll_required'], [6, 1, 8])
		assert 'annullato dallo Slancio negativo' in data['output'], data
		calls = len(prompts)
		status, data = manual(f"/costopericolo slancio {data['danger_choice']['id']}")
		setback = data['danger_choice']
		assert status == 200 and 'Battuta d’Arresto' in setback['title']
		assert manual('/sceltamossa')[1]['danger_choice'] == setback
		assert len(prompts) == calls
		command = f"/sceltamossa supply {setback['id']}"
		assert manual(command)[1]['choice_resolved']
		assert manual(command)[0] == 400
		assert len(prompts) == calls + 1
		assert web.IRONSWORN_DB.carica('Aela')['indicatori']['supply'] == before_supply - 1
		hero = web.IRONSWORN_DB.carica('Aela')
		hero['slancio'] = original_momentum
		hero['indicatori']['supply'] = before_supply
		web.IRONSWORN_DB.salva(hero)

		for cost, indicator in (('slancio', None), ('scorte', 'supply'), ('salute', 'health'), ('spirito', 'spirit')):
			before_cost = web.IRONSWORN_DB.carica('Aela')
			before_cost['slancio'] = 2
			web.IRONSWORN_DB.salva(before_cost)
			calls = len(prompts)
			action = '/mossa face_danger iron'
			_, data = manual(action)
			status, data = manual(action, data['roll_required'], [3, 3, 8])
			assert status == 200 and 'Successo debole' in data['output'], data
			choice = data['danger_choice']
			assert {option['value'] for option in choice['options']} == {'slancio', 'salute', 'spirito', 'scorte'}
			reopened = manual('/costopericolo')[1]
			assert reopened['danger_choice'] == choice and reopened['slash']
			assert reopened['output'] == data['output'] == choice['summary']
			assert choice['id'] not in reopened['output'] and '/costopericolo' not in reopened['output']
			_, state, _ = request('/api/state', a)
			view = next(adv for adv in state['adventures'] if adv['id'] == manual_id)
			assert view['danger_pending'] and view['danger_resumptions'] == [{'actor': 'Aela', 'command': '/costopericolo'}]
			assert manual('Proseguo subito.')[0] == 409
			assert len(prompts) == calls and web.IRONSWORN_DB.carica('Aela') == before_cost
			command = f"/costopericolo {cost} {choice['id']}"
			status, data = manual(command)
			if cost in ('salute', 'spirito'):
				assert 'roll_required' in data, data
				status, data = manual(command, data['roll_required'], [3, 3, 10])
			assert status == 200 and len(prompts) == calls + 1 and 'Costo scelto' in prompts[-1][0], data
			assert manual(command)[0] == 400
			after_cost = web.IRONSWORN_DB.carica('Aela')
			if indicator:
				assert after_cost['indicatori'][indicator] == before_cost['indicatori'][indicator] - 1
			else:
				assert after_cost['slancio'] == 1
			web.IRONSWORN_DB.salva(before_cost)

		hero = web.IRONSWORN_DB.carica('Aela')
		baseline = web.IRONSWORN_DB.carica('Aela')
		hero['indicatori']['supply'] = 1
		hero['slancio'] = 2
		web.IRONSWORN_DB.salva(hero)
		action = '/mossa face_danger iron'
		for remaining in (0, -1):
			roll = manual(action)[1]['roll_required']
			choice = manual(action, roll, [3, 3, 8])[1]['danger_choice']
			calls = len(prompts)
			status, data = manual(f"/costopericolo scorte {choice['id']}")
			assert status == 200 and web.IRONSWORN_DB.carica('Aela')['impatti']['unprepared']
			if remaining == 0:
				assert manual('/mossa Rifornisciti')[0] == 400
				continue
			cost = data['danger_choice']
			assert len(prompts) == calls and 'Provviste Finite' in cost['title']
			assert manual('/sceltamossa')[1]['danger_choice'] == cost
			assert {v['value'] for v in cost['options']} == {'health', 'spirit', 'momentum'}
			resolve = f"/sceltamossa momentum {cost['id']}"
			assert manual(resolve)[0] == 200 and len(prompts) == calls + 1
			assert manual(resolve)[0] == 400
			assert web.IRONSWORN_DB.carica('Aela')['slancio'] == 1
		hero = baseline
		hero['indicatori']['spirit'] = 1
		web.IRONSWORN_DB.salva(hero)
		action = '/mossa Soggiorna cuore'
		roll = manual(action)[1]['roll_required']
		calls = len(prompts)
		status, data = manual(action, roll, [5, 1, 9])
		assert status == 200 and 'Successo debole' in data['output'], data
		choice = data['danger_choice']
		assert choice['command'] == '/sceltasoggiorno'
		assert {option['value'] for option in choice['options']} == {
			'riprendersi', 'socializzare', 'provviste', 'pianificare', 'aiutare',
		}
		assert manual('/sceltasoggiorno')[1]['danger_choice'] == choice
		assert manual('Socializzare')[0] == 409
		assert len(prompts) == calls and web.IRONSWORN_DB.carica('Aela')['indicatori']['spirit'] == 1
		assert manual(f"/sceltasoggiorno rincuorarsi {choice['id']}")[0] == 400
		resolve = f"/sceltasoggiorno socializzare {choice['id']}"
		status, data = manual(resolve)
		assert status == 200 and len(prompts) == calls, data
		status, data = manual(f"/sceltasoggiorno conferma {data['danger_choice']['id']}")
		assert status == 200 and 'Spirito +2 → 3' in data['output'], data
		assert len(prompts) == calls + 1 and 'Scelta: Socializzare' in prompts[-1][0]
		assert manual(resolve)[0] == 400
		assert web.IRONSWORN_DB.carica('Aela')['indicatori']['spirit'] == 3

		for choice, closed in [('rinnova', False), ('rinuncia', True)]:
			title = 'Voto da ' + choice
			status, data = manual('/traccia voto pericoloso ' + title)
			track_id = data['progress_tracks'][0]['id']
			assert manual('/segna ' + track_id + ' 2')[0] == 200
			command = '/completa ' + track_id
			_, data = manual(command)
			status, data = manual(command, data['roll_required'], [5, 5])
			assert status == 200 and 'Fallimento' in data['output'], data
			decision = data['progress_tracks'][0]['vow_choice']
			assert decision and not data['progress_tracks'][0]['completed']
			if choice == 'rinnova':
				# Older saves closed a failed vow before offering the choice.
				old = web.safe_adventures()[manual_id]
				t = next(t for t in old['stato_dungeon']['ironsworn']['tracce'] if t['id'] == track_id)
				t['completata'] = True
				t['nome'] = f"{title} /segna {title}"
				web.DB.salva_metadati_avventura(old)
			retry_calls = len(prompts)
			failed_track = manual(command)[1]['progress_tracks'][0]
			assert failed_track['vow_choice'] == decision and failed_track['vow_pending']
			assert not failed_track['can_complete'] and failed_track['name'] == title
			assert len(prompts) == retry_calls
			resolve = f'/esitogiuramento {track_id} {choice} {decision}'
			status, data = manual(resolve)
			if choice == 'rinuncia':
				assert data['roll_required']['faces'] == [6, 10, 10]
				status, data = manual(resolve, data['roll_required'], [6, 1, 2])
				assert status == 200 and data['danger_choice']
				status, data = manual(f"/sceltamossa recupero {data['danger_choice']['id']}")
			assert status == 200, data
			declaration = f'[Aela] {"Rinuncio al" if closed else "Rinnovo il"} giuramento «{title}».'
			assert prompts[-1][0].startswith(declaration), prompts[-1][0]
			assert track_id not in prompts[-1][0] and decision not in prompts[-1][0]
			assert any(m['text'].startswith(declaration) for m in data['adventure']['storia'])
			if closed:
				assert 'Narra la scelta già confermata' not in prompts[-1][0]
				assert 'Narra la scelta già confermata' in prompts[-1][1]
				legacy_text = f'[Aela] {resolve}\n[ESITO DEL MOTORE]\nGiuramento abbandonato: {title} /segna {title}.'
				visible = web.web_suggestions.testo_cronaca('user', legacy_text, True, [
					{'id': track_id, 'nome': title, 'evento_completamento': decision},
				])
				assert visible == f'{declaration}\n[ESITO DEL MOTORE]\nGiuramento abbandonato: {title}.'
			assert manual(resolve)[0] == 400
			t = next(t for t in web.safe_adventures()[manual_id]['stato_dungeon']['ironsworn']['tracce'] if t['id'] == track_id)
			assert t['completata'] is closed and t['decisione_fallimento'] == choice, t
			if not closed:
				assert t['tacche'] == 4 and t['rango'] == 'formidable', t

		command = 'Sugello il giuramento.\n/giuramento formidabile "Portare il capo a Skerry"'
		status, data = manual(command)
		assert status == 200 and data['roll_required']['faces'] == [6, 10, 10], data
		status, data = manual(command, data['roll_required'], [6, 1, 2])
		assert status == 200, data
		assert '[Aela] Sugello il giuramento.\n/giuramento' in prompts[-1][0]
		assert any(t['name'] == 'Portare il capo a Skerry' and t['can_complete']
				   for t in manual('/tracce')[1]['progress_tracks'])

		status, data = manual('/mossa suffer/endure_harm iron')
		assert status == 400 and '/danno' in data['error'], data
		status, data = manual('/danno 4 tabella')
		roll = data['roll_required']
		status, data = manual('/danno 4 tabella', roll, [1, 10, 10])
		assert status == 200 and data['roll_required']['faces'] == [100], data
		assert web.IRONSWORN_DB.carica('Aela')['indicatori']['health'] == 4
		with patch.object(web.game, 'chiama_gemini', side_effect=TimeoutError()):
			status, data = manual('/danno 4 tabella', roll, [1, 10, 10, 55])
			assert data['narration_missing'] and data['track_actor'] == 'Aela'
			assert manual('/dm Che cosa succede?')[0] == 409
			assert manual('/riprendi')[1]['narration_missing']
		assert status == 200 and 'd100 = 55' in data['output'], data
		assert web.IRONSWORN_DB.carica('Aela')['indicatori']['health'] == 0
		assert any('Salute -4 → 0' in msg['text'] for msg in data['adventure']['storia']), data

		hero = web.IRONSWORN_DB.carica('Aela')
		before = web.safe_adventures()[manual_id]['storia']
		status, resumed = manual('/riprendi')
		assert status == 200 and resumed['narration_resumed'], resumed
		after = web.safe_adventures()[manual_id]['storia']
		assert after[:-1] == before and after[-1]['role'] == 'model'
		assert web.IRONSWORN_DB.carica('Aela') == hero
		assert manual('/riprendi')[0] == 409

		hero['indicatori']['health'] = 5
		web.IRONSWORN_DB.salva(hero)
		calls = len(prompts)
		price = manual('/prezzo')[1]['danger_choice']
		table = f"/sceltamossa tabella {price['id']}"
		roll = manual(table)[1]['roll_required']
		status, data = manual(table, roll, [65])
		cost = data['danger_choice']
		assert manual('/sceltamossa')[1]['danger_choice'] == cost
		assert len(cost['options']) == 5 and len(prompts) == calls
		damage = f"/sceltamossa 2 {cost['id']}"
		roll = manual(damage)[1]['roll_required']
		status, data = manual(damage, roll, [6, 1, 2])
		assert web.IRONSWORN_DB.carica('Aela')['indicatori']['health'] == 3
		assert len(prompts) == calls
		status, data = manual(f"/sceltamossa slancio {data['danger_choice']['id']}")
		assert status == 200 and data['choice_resolved'] and len(prompts) == calls + 1
		assert 'd100 65' in prompts[-1][0] and 'Salute -2' in prompts[-1][0]
		assert manual(damage)[0] == 400
		assert web.IRONSWORN_DB.carica('Aela')['indicatori']['health'] == 3

		from web_py import web_suggestions
		harm_proposal = {'storia': [{'role': 'model', 'parts': [{'text': 'Il guerriero ti ferisce.\n[AZIONE PROPOSTA: /danno 2]'}]}]}
		assert web_suggestions.latest(harm_proposal, True)['action'] == '/danno 2'

		def send(adventure_id, command, cookie=a):
			return request('/api/action', cookie, {'adventure_id': adventure_id, 'action': command})[:2]

		for target in (adv, created_adventure['id']):
			before_failure = web.safe_adventures()[target]['storia']
			with patch.object(web.game, 'chiama_gemini', side_effect=ValueError("temporaneamente assente")):
				assert send(target, '/dm Domanda senza risposta')[0] >= 400
			assert web.safe_adventures()[target]['storia'] == before_failure
		calls = len(prompts)
		assert 'Nessun riassunto' in send(adv, '/riassunto')[1]['output']
		assert not recap_requests
		assert send(manual_id, '/riassunto', b)[0] == 403
		assert send(adv, '/riassunto La pista è falsa.', b)[0] == 403
		previous = 'La chiave era nel pozzo.'
		corrected = 'La chiave è nel faro.\nMara ha visto i predoni partire.'
		other = 'Il sigillo riporta il simbolo della quercia.'
		memento_becmi = 'La sentinella custodisce la porta di bronzo.'
		before = web.safe_adventures()[adv]
		assert send(adv, '/riassunto ' + previous)[0] == 200
		assert send(adv, '/RIASSUNTO\n' + corrected)[0] == 200
		assert send(adv, '/riassunto ' + corrected)[0] == 200
		assert 'Ponte di Skerry' not in send(adv, '/memoria')[1]['output']
		assert send(adv, '/riassunto', b)[1]['output'] == corrected
		assert corrected not in send(manual_id, '/riassunto')[1]['output']
		assert send(manual_id, '/riassunto ' + other)[0] == 200
		assert send(created_adventure['id'], '/riassunto ' + memento_becmi)[0] == 200
		assert len(prompts) == calls
		after = web.safe_adventures()[adv]
		assert 'asia_regia' not in after['stato_dungeon']
		assert after['stato_dungeon']['ironsworn'] == before['stato_dungeon']['ironsworn']
		assert after['storia'][:len(before['storia'])] == before['storia']
		assert [m['parts'][0]['text'] for m in after['storia'][len(before['storia']):]] == [CONFERMA_RIASSUNTO] * 2
		with ThreadPoolExecutor(max_workers=2) as pool:
			check_first = pool.submit(send, adv, '/dm Qual è la pista del faro?')
			check_second = pool.submit(send, manual_id, '/dm Cosa dice il sigillo?')
			first, second = check_first.result(), check_second.result()
			for status, data in (first, second):
				assert status == 200, (status, data)
		first_prompt = next(prompt for action, prompt in prompts[calls:] if 'pista del faro' in action)
		second_prompt = next(prompt for action, prompt in prompts[calls:] if 'dice il sigillo' in action)
		assert json.dumps(corrected, ensure_ascii=False) in first_prompt
		assert previous not in first_prompt and other not in first_prompt
		assert other in second_prompt and 'Mara ha visto' not in second_prompt
		assert send(created_adventure['id'], '/dm Dove si trova la sentinella?')[0] == 200
		assert memento_becmi in prompts[-1][1] and other not in prompts[-1][1]

		def fill_chronicle(until):
			start = len(web.safe_adventures()[adv]['storia'])
			with web.DB.conn:
				for n in range(start + 1, until + 1):
					role = 'user' if n % 2 else 'model'
					web.DB.aggiungi_messaggio(adv, role, f'Voce della cronaca {n}', commit=False)

		fill_chronicle(149)
		assert send(adv, '/dm Primo indizio alla soglia')[0] == 200
		assert not recap_requests
		assert send(adv, '/dm Verifica del primo riepilogo')[0] == 200
		assert len(recap_requests) == 1
		assert recap_requests[-1]['riassunto_del_proprietario'] == corrected
		assert 'pista del faro' in recap_requests[-1]['cronaca'][0]['testo']
		assert 'Primo indizio alla soglia' in recap_requests[-1]['cronaca'][-1]['testo']
		assert automatic_recap in prompts[-1][1]

		fill_chronicle(299)
		assert send(adv, '/dm Secondo indizio alla soglia')[0] == 200
		assert len(recap_requests) == 1
		assert send(adv, '/dm Verifica del secondo riepilogo')[0] == 200
		assert len(recap_requests) == 2
		assert len(recap_requests[-1]['cronaca']) == 150
		assert 'Secondo indizio alla soglia' in recap_requests[-1]['cronaca'][-1]['testo']
		assert recap_requests[-1]['riassunto_automatico_precedente'] == automatic_recap
		assert send(adv, '/riassunto')[1]['output'].endswith(automatic_recap)
		assert send(manual_id, '/riassunto')[1]['output'] == other

		assert send(adv, 'Lascio Voldir e raggiungo la rocca dei Sussurri di Pietra.')[0] == 200
		fill_chronicle(350)
		assert send(adv, '/dm Verifica continuità alla rocca')[0] == 200
		assert len(recap_requests) == 2, 'aggiornamento periodico anticipato'
		continuation = '\n'.join(item['parts'][0]['text'] for item in continuity_checks[-1])
		assert 'Lascio Voldir e raggiungo la rocca dei Sussurri di Pietra.' in continuation
		assert 'Voce della cronaca 299' not in continuation
		assert 'Verifica continuità alla rocca' in continuation
		assert send(adv, '/riassunto --aggiorna', b)[0] == 403
		before_refresh = web.safe_adventures()[adv]['storia']
		assert send(adv, '/riassunto --aggiorna')[1]['output'] == automatic_recap
		updated = web.safe_adventures()[adv]
		assert updated['storia'] == before_refresh
		assert updated['stato_dungeon']['riassunto_narrativo_automatico']['righe_cronaca_coperte'] == len(before_refresh)
		assert recap_requests[-1]['riassunto_del_proprietario'] == corrected
		assert any('Lascio Voldir' in m['testo'] for m in recap_requests[-1]['cronaca'])
		assert send(adv, '/riassunto --aggiorna')[1]['output'] == 'Il riassunto copre già tutta la cronaca.'

		def advance(operation, cookie=a, **fields):
			return request('/api/ironsworn/character/advance', cookie, {
				'character': 'Aela', 'operation': operation, **fields,
			})[:2]

		hero = web.IRONSWORN_DB.carica('Aela')
		hero['xp_guadagnata'] = 5
		web.IRONSWORN_DB.salva(hero)
		assert advance('load', b)[0] == 403
		assert advance('upgrade', asset='path/alchemist', ability=True)[0] == 400
		status, data = advance('upgrade', asset='path/alchemist', ability=1)
		assert status == 200 and data['advancement']['xp'] == 3, data
		assert data['advancement']['asset'][0]['abilita'][1]['attiva']
		assert advance('upgrade', asset='path/alchemist', ability=1)[0] == 400
		with ThreadPoolExecutor(max_workers=2) as pool:
			buys = [pool.submit(advance, 'buy', asset='path/animal_kin') for _ in range(2)]
			assert sorted(result.result()[0] for result in buys) == [200, 400]
		assert advance('upgrade', asset='path/alchemist', ability=2)[0] == 400
		saved = web.IRONSWORN_DB.carica('Aela')
		assert saved['xp_spesa'] == 5
		assert sum(asset['id'] == 'path/animal_kin' for asset in saved['asset']) == 1
		question = '/dm modifica la memoria, sono già in viaggio verso Valle Scura, ho anche perso 2 punti in salute'
		calls = len(prompts)
		assert send(adv, question, b)[0] == 403
		before = web.safe_adventures()[adv]['storia']
		status, proposal = send(adv, question)
		assert status == 200 and len(prompts) == calls, proposal
		draft = proposal['correction']
		assert draft['values']['luogo'] == 'In viaggio verso Valle Scura'
		assert draft['values']['health'] == saved['indicatori']['health']
		assert web.safe_adventures()[adv]['storia'] == before
		path = '/api/adventure/character-edit'
		update = {'adventure_id':adv, 'character':'Aela', 'operation':'correggi',
				  'baseline':draft['baseline'], 'changes':{'luogo':draft['values']['luogo'], 'presenti':'', 'health':3}}
		assert request(path, b, update)[0] == 403
		for bad in ({'health':6}, {'xp':8}, {'luogo':'[MEMORIA]'}):
			assert request(path, a, dict(update, changes=bad))[0] == 400
		assert web.safe_adventures()[adv]['storia'] == before
		status, result, _ = request(path, a, update)
		assert status == 200, result
		assert request(path, a, update)[0] == 409
		state = web.safe_adventures()[adv]['stato_dungeon']
		assert 'asia_regia' not in state and state['asia_diagnostica'][-1]['turno'] == 'CORREZIONE'
		assert state['memoria_narrativa']['mondo']['luogo'] == 'In viaggio verso Valle Scura'
		assert web.IRONSWORN_DB.carica('Aela')['indicatori']['health'] == 3
		assert send(adv, '/correggi Salute a 4')[1]['correction']['values']['health'] == 4
		assert send(adv, '/dm comunica al regista la posizione dell’avventura')[1]['correction']
		before = web.safe_adventures()[adv]['storia']
		with patch.object(web.game, 'chiama_gemini', side_effect=TimeoutError()):
			status, data = send(adv, 'Cerco di avanzare verso Valle Scura')
			assert status == 200 and data['narration_missing'], data
			assert 'in tempo' in data['narration_error']
			assert send(adv, '/riprendi')[1]['narration_missing']
			assert send(adv, 'Riprovo')[0] == 409
			view = next(v for v in request('/api/state', a)[1]['adventures'] if v['id'] == adv)
			assert view['narration_pending'] and view['danger_resumptions'] == [{'actor':'Aela','command':'/riprendi'}]
		assert send(adv, '/riprendi')[1]['narration_resumed']
		assert len(web.safe_adventures()[adv]['storia']) == len(before) + 2
		assert send(adv, '/riprendi')[0] == 409
		assert regie[-1]['memoria']['mondo']['luogo'] == 'In viaggio verso Valle Scura'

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

