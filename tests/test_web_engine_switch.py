import re
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCENARIO = r'''
import json
import os
import subprocess
import tempfile
import threading
import web_py.web_main as web
from IRONSWORN import ironsworn_personaggio as pgmod

owner = web.AUTH_STORE.authenticate('owner', 'Owner-password-123')
_, hero = web.game.normalizza_personaggio_json('Thorin', {})
web.DB.salva_personaggio(hero)
web.AUTH_STORE.claim_character(owner['id'], 'Thorin')
web.DB.salva_metadati_avventura({'id': 'legacy-ui', 'titolo': 'Avventura BECMI', 'eroe': 'Thorin',
	'party': ['Thorin'], 'storia': [], 'stato_dungeon': {}})
web.DB.aggiungi_messaggio('legacy-ui', 'model', 'Cronaca BECMI')
web.AUTH_STORE.add_adventure_owner(owner['id'], 'legacy-ui')
web.AUTH_STORE.add_member(owner['id'], 'legacy-ui')
becmi_guest = web.AUTH_STORE.add_user('ospite-becmi', 'Ospite-password-123')
web.AUTH_STORE.add_member(becmi_guest['id'], 'legacy-ui')
web.AUTH_STORE.create_session(becmi_guest['id'])
web.IRONSWORN_DB.crea(pgmod.crea_personaggio('Aela',
	{'edge': 3, 'heart': 2, 'iron': 2, 'shadow': 1, 'wits': 1},
	['path/alchemist', 'combat_talent/archer', 'companion/hound']), owner['id'])
web.AUTH_STORE.add_user('ospite', 'Ospite-password-123')
guest = web.AUTH_STORE.authenticate('ospite', 'Ospite-password-123')
for name, user_id in [('Brenn', owner['id']), ('Cora', guest['id'])]:
	web.IRONSWORN_DB.crea(pgmod.crea_personaggio(name,
		{'edge': 3, 'heart': 2, 'iron': 2, 'shadow': 1, 'wits': 1},
		['path/alchemist', 'combat_talent/archer', 'companion/hound']), user_id)
web.DB.salva_metadati_avventura({'id': 'iron-ui', 'titolo': 'Avventura Ironsworn', 'eroe': 'Aela',
	'party': ['Aela', 'Cora', 'Brenn'], 'storia': [], 'stato_dungeon': {'motore': 'ironsworn'}})
web.DB.aggiungi_messaggio('iron-ui', 'model', 'Cronaca Ironsworn')
web.AUTH_STORE.add_adventure_owner(owner['id'], 'iron-ui')
web.AUTH_STORE.add_member(owner['id'], 'iron-ui')
web.AUTH_STORE.add_member(guest['id'], 'iron-ui')
web.AUTH_STORE.create_session(owner['id'])
web.game.chiama_gemini = lambda *args, **kwargs: "Inizia una nuova avventura."

script = """
(async () => {
  const check = (condition, message) => { if (!condition) throw new Error(message); };
  try {
	check(testIntervals.get(pollMultiplayer) === 5000 && testIntervals.get(heartbeat) === 40000,
	  'intervalli di polling e presenza');
	await new Promise(resolve => setTimeout(resolve, 300));
	const login = await api('/api/login', {username:'owner', password:'Owner-password-123'});
	await showGame(login.user);
	check(!document.getElementById('characterList').hidden && document.getElementById('ironswornCharacterList').hidden, 'lista iniziale BECMI');
	check(document.getElementById('characterList').textContent.includes('Thorin'), 'personaggio BECMI');
	check(document.getElementById('adventureList').textContent.includes('Avventura BECMI'), 'avventura BECMI');
	check(!document.getElementById('adventureList').textContent.includes('Avventura Ironsworn'), 'avventura Ironsworn nella lista BECMI');
	check(document.getElementById('messages').textContent.includes('Cronaca BECMI'), 'cronaca BECMI');
	check(document.querySelector('.adv.active')?.dataset.id === 'legacy-ui', 'selezione BECMI');
	const actorSelect = document.getElementById('actionActor');
	check(actorSelect.value === 'Thorin', 'personaggio predefinito BECMI');
	check(actorSelect.options[0].textContent === 'Gruppo', 'Gruppo prima voce anche con un solo personaggio');
	document.querySelector('input[name="engineMode"][value="ironsworn"]').click();
	check(document.getElementById('characterList').hidden && !document.getElementById('ironswornCharacterList').hidden, 'lista Ironsworn');
	check(document.getElementById('ironswornCharacterList').textContent.includes('Aela'), 'personaggio Ironsworn');
	check(document.getElementById('adventureList').textContent.includes('Avventura Ironsworn'), 'avventura Ironsworn');
	check(!document.getElementById('adventureList').textContent.includes('Avventura BECMI'), 'avventura BECMI nella lista Ironsworn');
	check(!document.getElementById('messages').textContent.includes('Cronaca BECMI') && !document.getElementById('messages').textContent.includes('Cronaca Ironsworn'), 'cronaca pulita al cambio modalitÃ ');
	check(!document.querySelector('.adv.active'), 'nessuna partita selezionata');
	await refresh(true);
	check(!document.querySelector('.adv.active') && !document.getElementById('messages').textContent.includes('Cronaca Ironsworn'), 'il refresh non seleziona la partita');
	document.querySelector('.adv[data-id="iron-ui"]').click();
	check(document.getElementById('messages').textContent.includes('Cronaca Ironsworn'), 'cronaca Ironsworn selezionata');
	check(document.querySelector('.adv.active')?.dataset.id === 'iron-ui', 'selezione Ironsworn');
	check(actorSelect.value === '', 'Gruppo predefinito con più personaggi che utenti online');
	check(state.adventures.find(item => item.id === 'iron-ui').online_member_count === 1,
	  'presenza: esclude i membri offline e conta una volta sola chi ha più sessioni');
	check(Array.from(actorSelect.options, option => option.textContent).join(',') === 'Gruppo,Aela,Brenn', 'Gruppo prima dei propri personaggi');
	actorSelect.value = 'Brenn';
	actorSelect.dispatchEvent(new Event('change'));
	await refresh(true);
	check(actorSelect.value === 'Brenn', 'scelta mantenuta dopo il refresh');
	document.getElementById('commandsBtn').click();
	const shortcuts = Array.from(document.querySelectorAll('.command-shortcut'));
	check(shortcuts.some(button => button.textContent.startsWith('/mossa ')), 'comandi Ironsworn');
	check(!shortcuts.some(button => button.textContent.startsWith('/torcia')), 'comandi BECMI esclusi');
	shortcuts.find(button => button.textContent === '/scheda').click();
	await sendAction();
	check(document.getElementById('inventoryContent').textContent.includes('Brenn'), 'comando inviato per il personaggio selezionato');
	closeInventory();
	document.getElementById('action').value = 'Aela: /scheda';
	await sendAction();
	check(document.getElementById('inventoryContent').textContent.includes('Aela'), 'prefisso esplicito prioritario sul selettore');
	check(actorSelect.value === 'Brenn', 'il prefisso vale per il singolo invio');
	closeInventory();
	document.getElementById('newCharBtn').click();
	check(document.getElementById('charEngineLabel').textContent === 'Ironsworn' && !document.getElementById('ironswornCharFields').hidden, 'creazione Ironsworn');
	const assetSelect = document.querySelector('.ironsworn-asset');
	const hound = assetSelect.querySelector('option[value="companion/hound"]');
	const archer = assetSelect.querySelector('option[value="combat_talent/archer"]');
	check(hound.textContent.startsWith('Hound — Your hound'), 'descrizione del compagno nell’opzione');
	check(archer.textContent.startsWith('Archer — When you Secure an Advantage'), 'descrizione dell’abilità senza link');
	assetSelect.value = hound.value;
	assetSelect.dispatchEvent(new Event('change'));
	check(assetSelect.nextElementSibling.textContent === 'Your hound is your steadfast companion.', 'descrizione selezionata');
	document.getElementById('characterDialog').close();
	document.getElementById('newBtn').click();
	check(document.getElementById('advEngine').value === 'ironsworn', 'avventura nuova Ironsworn');
	document.getElementById('adventureDialog').close();
	document.querySelector('input[name="engineMode"][value="dnd"]').click();
	check(!document.getElementById('messages').textContent.includes('Cronaca Ironsworn') && !document.getElementById('messages').textContent.includes('Cronaca BECMI'), 'cronaca pulita al ritorno');
	await refresh(true);
	check(!document.querySelector('.adv.active'), 'nessuna selezione BECMI dopo refresh');
	document.querySelector('.adv[data-id="legacy-ui"]').click();
	check(document.getElementById('messages').textContent.includes('Cronaca BECMI'), 'ritorno alla cronaca BECMI');
	document.getElementById('newCharBtn').click();
	check(document.getElementById('charEngineLabel').textContent === 'BECMI' && !document.getElementById('dndCharFields').hidden, 'creazione BECMI');
	document.getElementById('characterDialog').close();
	await refresh(true);
	const nativeFetch = window.fetch;
	let stateRequests = 0;
	let holdNextRefresh = true;
	let interruptedSignal;
	window.fetch = (url, options) => {
	  if (url === '/api/state') {
		stateRequests++;
		if (holdNextRefresh) {
		  holdNextRefresh = false;
		  interruptedSignal = options.signal;
		  return new Promise((resolve, reject) => {
			interruptedSignal.addEventListener('abort', () => reject(interruptedSignal.reason), {once:true});
		  });
		}
	  }
	  return nativeFetch(url, options);
	};
	const pending = refresh();
	document.getElementById('newCharBtn').click();
	check(interruptedSignal.aborted, 'refresh già in corso interrotto all’apertura');
	await pending;
	const raceOption = document.getElementById('charRace').options[0];
	await refresh(true);
	check(stateRequests === 1 && raceOption === document.getElementById('charRace').options[0],
	  'select del personaggio stabile durante il refresh');
	let closed = new Promise(resolve => characterDialog.addEventListener('close', resolve, {once:true}));
	document.getElementById('cancelChar').click();
	await closed;
	check(stateRequests >= 2, 'refresh immediato dopo Annulla personaggio');
	while (stateRefresh) await new Promise(resolve => setTimeout(resolve, 10));

	document.getElementById('newCharBtn').click();
	document.getElementById('charName').value = 'Viandante';
	closed = new Promise(resolve => characterDialog.addEventListener('close', resolve, {once:true}));
	document.getElementById('createChar').click();
	await closed;
	while (stateRefresh) await new Promise(resolve => setTimeout(resolve, 10));
	check(state.my_characters.some(character => character.nome === 'Viandante'),
	  'personaggio visibile dopo il salvataggio ' + document.getElementById('refreshError').textContent);

	document.getElementById('newBtn').click();
	const beforeAdventureRefresh = stateRequests;
	const partyOption = document.getElementById('advParty').options[0];
	await refresh();
	check(stateRequests === beforeAdventureRefresh && partyOption === document.getElementById('advParty').options[0],
	  'select del party stabile durante il refresh');
	closed = new Promise(resolve => adventureDialog.addEventListener('close', resolve, {once:true}));
	document.getElementById('cancelAdv').click();
	await closed;
	check(stateRequests > beforeAdventureRefresh, 'refresh immediato dopo Annulla avventura');
	while (stateRefresh) await new Promise(resolve => setTimeout(resolve, 10));

	document.getElementById('newBtn').click();
	document.getElementById('advTitle').value = 'Nuova prova';
	document.getElementById('advParty').value = 'Viandante';
	closed = new Promise(resolve => adventureDialog.addEventListener('close', resolve, {once:true}));
	document.getElementById('createAdv').click();
	await closed;
	while (stateRefresh) await new Promise(resolve => setTimeout(resolve, 10));
	check(state.adventures.some(adventure => adventure.id === activeId && adventure.titolo === 'Nuova prova'),
	  'avventura aperta dopo il salvataggio');

	const backgroundRequests = [];
	window.fetch = (url, options) => {
	  if (url.startsWith('/api/')) backgroundRequests.push(url);
	  return nativeFetch(url, options);
	};
	await pollMultiplayer();
	await heartbeat();
	check(backgroundRequests.join(',') === '/api/presence', 'in solitario esegue soltanto il controllo presenza');

	selectAdventure('legacy-ui');
	const snapshot = state;
	const adventureButton = document.querySelector('.adv.active');
	const raceOptionAfter = document.getElementById('charRace').options[0];
	const actionInput = document.getElementById('action');
	actionInput.value = 'Controllo il corridoio';
	actionInput.focus();
	const message = document.getElementById('messages').firstElementChild;
	await pollMultiplayer();
	check(backgroundRequests[1] === '/api/state?revision=' + snapshot.revision, 'polling condizionale in multiplayer');
	check(state === snapshot && document.getElementById('messages').firstElementChild === message,
	  'senza modifiche conserva lo stato e i messaggi');
	check(actionInput === document.activeElement, 'il polling non sposta il cursore');

	showInventory('Thorin');
	const inventory = document.getElementById('inventoryContent');
	check(!inventory.textContent.includes('Lanterna del faro'), 'inventario iniziale');
	const edit = {adventure_id:'legacy-ui', character:'Thorin'};
	const {values} = await api('/api/adventure/character-edit', {...edit, operation:'load'});
	await api('/api/adventure/character-edit', {...edit, operation:'save', baseline:values,
	  changes:{equip:[...values.equip, 'Lanterna del faro']}});
	await pollMultiplayer();
	check(state.revision !== snapshot.revision && inventory.textContent.includes('Lanterna del faro'),
	  'la modifica raggiunge l’inventario già aperto');
	check(document.getElementById('messages').textContent.includes('Correzione del creatore'),
	  'la cronaca riceve la modifica');
	check(document.querySelector('.adv.active') === adventureButton &&
	  document.getElementById('charRace').options[0] === raceOptionAfter &&
	  actionInput.value === 'Controllo il corridoio', 'liste, opzioni e bozza conservate durante l’aggiornamento');
	window.fetch = nativeFetch;
	document.body.dataset.testResult = 'PASS';
  } catch (error) {
	document.body.dataset.testResult = 'FAIL: ' + error.message;
  }
})();
""".strip()
from web_py import web_handler

web_handler.PAGE = web_handler.PAGE.replace(
    ' defer></script>', '></script>'
)
web_handler.PAGE = web_handler.PAGE.replace(
    '<script src="/javascript/app.js?',
    '<script>const testIntervals = new Map(); window.setInterval = (fn, delay) => testIntervals.set(fn, delay);</script>'
    '<script src="/javascript/app.js?'
)

web_handler.PAGE = web_handler.PAGE.replace(
    '</body>',
    '<script>\n' + script + '\n</script>\n</body>'
)
with web.ThreadingHTTPServer(('127.0.0.1', 0), web.WebHandler) as server:
	thread = threading.Thread(target=server.serve_forever, daemon=True)
	thread.start()
	try:
		with tempfile.TemporaryDirectory() as profile:
			run = subprocess.run([os.environ['TEST_BROWSER'], '--headless', '--disable-gpu', '--no-sandbox',
				'--no-first-run', '--disable-background-networking', '--user-data-dir=' + profile,
				'--virtual-time-budget=10000', '--dump-dom', f'http://127.0.0.1:{server.server_port}/'],
				capture_output=True, text=True, timeout=60, encoding="utf-8", errors="replace",)
			if run.returncode != 0 or 'data-test-result="PASS"' not in run.stdout:
				import re

				result = re.search(r'data-test-result="([^"]+)"', run.stdout)
				error = re.search(r'data-test-error="([^"]+)"', run.stdout)

				diagnostic = (
					f"returncode={run.returncode}\n"
					f"STDOUT:\n{run.stdout[-4000:]}\n"
					f"STDERR:\n{run.stderr[-2000:]}"
				)

				raise AssertionError(
					f"{error.group(1) if error else (result.group(1) if result else 'nessun risultato')}\n"
					f"{diagnostic}"
				)
	finally:
		server.shutdown()
		thread.join()
		web.DB.chiudi()
'''


def browser_path():
	for name in ('chromium', 'chromium-browser', 'google-chrome', 'msedge'):
		if shutil.which(name):
			return shutil.which(name)
	for root in (os.environ.get('PROGRAMFILES', ''), os.environ.get('PROGRAMFILES(X86)', '')):
		for path in (Path(root, 'Google', 'Chrome', 'Application', 'chrome.exe'),
					 Path(root, 'Microsoft', 'Edge', 'Application', 'msedge.exe')):
			if path.is_file():
				return str(path)
	return None


class TestWebEngineSwitch(unittest.TestCase):
	def test_browser_switch_and_legacy_saves(self):
		browser = browser_path()
		if not browser:
			self.skipTest('Browser Chromium non disponibile')
		with tempfile.TemporaryDirectory() as directory:
			Path(directory, 'utenti_web.json').write_text('{"users": []}', encoding='utf-8')
			env = os.environ.copy()
			env.pop('RENDER', None)
			env.pop('RENDER_SERVICE_ID', None)
			env.update(DND_DATA_DIR=directory, DB_LOCATION='local', WEB_USERNAME='owner',
					   DnD_USER_PASSWORD='Owner-password-123', GEMINI_API_KEY='fake-for-test', TEST_BROWSER=browser)
			run = subprocess.run(
				[sys.executable, "-B", "-c", SCENARIO],
				cwd=Path(__file__).resolve().parents[1],
				env=env,
				capture_output=True,
				text=True,
				encoding="utf-8",
				errors="replace",
				timeout=90,
			)

		self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == '__main__':
	unittest.main()

