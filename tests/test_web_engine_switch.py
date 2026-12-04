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
web.DB.aggiungi_messaggio('legacy-ui', 'model', 'Cronaca BECMI\n[AZIONE PROPOSTA: Controllo la porta.]')
web.AUTH_STORE.add_adventure_owner(owner['id'], 'legacy-ui')
web.AUTH_STORE.add_member(owner['id'], 'legacy-ui')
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
web.DB.aggiungi_messaggio('iron-ui', 'model', 'Cronaca Ironsworn, digita `/mossa gather_information wits`.')
web.AUTH_STORE.add_adventure_owner(owner['id'], 'iron-ui')
web.AUTH_STORE.add_member(owner['id'], 'iron-ui')
web.AUTH_STORE.add_member(guest['id'], 'iron-ui')
web.AUTH_STORE.create_session(owner['id'])
web.game.chiama_gemini = lambda *args, **kwargs: "Inizia una nuova avventura."

script = """
(async () => {
  const check = (condition, message) => { if (!condition) throw new Error(message); };
  try {
	await new Promise(resolve => setTimeout(resolve, 300));
	const login = await api('/api/login', {username:'owner', password:'Owner-password-123'});
	await showGame(login.user);
	check(!document.getElementById('characterList').hidden && document.getElementById('ironswornCharacterList').hidden, 'lista iniziale BECMI');
	check(document.getElementById('characterList').textContent.includes('Thorin'), 'personaggio BECMI');
	check(document.getElementById('adventureList').textContent.includes('Avventura BECMI'), 'avventura BECMI');
	check(!document.getElementById('adventureList').textContent.includes('Avventura Ironsworn'), 'avventura Ironsworn nella lista BECMI');
	check(document.getElementById('messages').textContent.includes('Cronaca BECMI'), 'cronaca BECMI');
	check(document.querySelector('.accept-suggestion')?.ariaLabel.includes('Controllo la porta'), 'proposta BECMI');
	check(document.querySelector('.accept-suggestion').textContent === '→', 'freccia per la proposta BECMI');
	check(document.querySelector('.adv.active')?.dataset.id === 'legacy-ui', 'selezione BECMI');
	const actorSelect = document.getElementById('actionActor');
	check(actorSelect.value === 'Thorin', 'personaggio predefinito BECMI');
	check(actorSelect.options[0].textContent === 'Gruppo', 'Gruppo prima voce anche con un solo personaggio');
	const dice = document.getElementById('partyDiceToggle');
	check(dice.querySelector('svg') && dice.textContent === 'PG' && dice.getAttribute('aria-pressed') === 'true', 'dado attivo in BECMI interattiva');
	const activeDiceColor = getComputedStyle(dice).backgroundColor;
	const originalOpen = window.open;
	const dicePopups = [];
	window.open = (...args) => { dicePopups.push(args); return {focus() {}}; };
	await dice.onclick();
	check(dice.textContent === 'DM' && dice.getAttribute('aria-pressed') === 'false' && !dice.disabled, 'dado in stato automatico BECMI');
	check(getComputedStyle(dice).backgroundColor !== activeDiceColor, 'colore del dado aggiornato cambiando modalità');
	await dice.onclick();
	await refresh(true);
	check(dice.textContent === 'PG' && dice.getAttribute('aria-pressed') === 'true', 'dado riattivato tornando a interattiva');
	check(dicePopups.length === 0 && !manualDiceDialog.open && !document.body.classList.contains('inventory-open'), 'nessuna finestra cambiando modalità BECMI');
	document.querySelector('input[name="engineMode"][value="ironsworn"]').click();
	check(document.getElementById('characterList').hidden && !document.getElementById('ironswornCharacterList').hidden, 'lista Ironsworn');
	check(document.getElementById('ironswornCharacterList').textContent.includes('Aela'), 'personaggio Ironsworn');
	check(document.getElementById('adventureList').textContent.includes('Avventura Ironsworn'), 'avventura Ironsworn');
	check(!document.getElementById('adventureList').textContent.includes('Avventura BECMI'), 'avventura BECMI nella lista Ironsworn');
	check(!document.getElementById('messages').textContent.includes('Cronaca BECMI') && !document.getElementById('messages').textContent.includes('Cronaca Ironsworn'), 'cronaca pulita al cambio modalitÃ ');
	check(!document.querySelector('.adv.active'), 'nessuna partita selezionata');
	check(dice.disabled && dice.textContent === '—', 'dado neutro senza partita');
	await refresh(true);
	check(!document.querySelector('.adv.active') && !document.getElementById('messages').textContent.includes('Cronaca Ironsworn'), 'il refresh non seleziona la partita');
	document.querySelector('.adv[data-id="iron-ui"]').click();
	check(dice.textContent === 'Auto' && dice.getAttribute('aria-pressed') === 'false' && !dice.disabled, 'dado automatico Ironsworn');
	check(document.getElementById('messages').textContent.includes('Cronaca Ironsworn'), 'cronaca Ironsworn selezionata');
	check(!document.getElementById('messages').textContent.includes('/mossa'), 'comando della proposta riservato');
	check(document.getElementById('messages').textContent.includes('oppure digita come vuoi procedere'), 'alternativa libera');
	const suggestedIcon = document.querySelector('.accept-suggestion [data-stat-icon="wits"]');
	check(suggestedIcon && document.querySelector('.accept-suggestion').ariaLabel.includes('Astuzia'), 'icona Astuzia nella mossa proposta');
	check(!document.getElementById('editPartyBtn').hidden, 'matita per il creatore Ironsworn');
	document.querySelector('#party .character-sheet[data-character="Aela"]').click();
	const sheetIcons = [...document.querySelectorAll('#inventoryContent [data-stat-icon]')];
	check(sheetIcons.length === 5 && new Set(sheetIcons.map(icon => icon.textContent)).size === 5, 'cinque icone nella scheda Ironsworn');
	check(sheetIcons.find(icon => icon.dataset.statIcon === 'wits').textContent === suggestedIcon.textContent, 'stessa icona nella proposta e nella scheda');
	check(document.querySelector('#inventoryContent [data-stat-icon="edge"]').closest('div').querySelector('dd').textContent === '3', 'valore di Agilità nella scheda');
	closeInventory();
	document.querySelector('#party .inventory-button[data-character="Aela"]').click();
	check(document.getElementById('inventoryContent').textContent.includes('Inventario vuoto'), 'inventario Ironsworn');
	closeInventory();
	check(document.querySelector('.adv.active')?.dataset.id === 'iron-ui', 'selezione Ironsworn');
	check(actorSelect.value === '', 'Gruppo predefinito con più personaggi che utenti online');
	check(state.adventures.find(item => item.id === 'iron-ui').online_member_count === 1,
	  'presenza: esclude i membri offline e conta una volta sola chi ha più sessioni');
	check(Array.from(actorSelect.options, option => option.textContent).join(',') === 'Gruppo,Aela,Brenn', 'Gruppo prima dei propri personaggi');
	const fetchBeforePolling = window.fetch;
	let onlineCount = 1, statePolls = 0, heartbeats = 0;
	window.fetch = async (url, options) => {
	  if (url === '/api/presence') {
		heartbeats++;
		check(JSON.parse(options.body).adventure_id === 'iron-ui', 'presenza della partita attiva');
		return Response.json({ok:true, online_member_count:onlineCount});
	  }
	  const response = await fetchBeforePolling(url, options);
	  if (url !== '/api/state' || !response.ok) return response;
	  statePolls++;
	  const snapshot = await response.json();
	  snapshot.adventures.find(item => item.id === 'iron-ui').online_member_count = onlineCount;
	  return Response.json(snapshot);
	};
	const fastPoll = pollingTimers.get(2500);
	const heartbeat = pollingTimers.get(40000);
	await fastPoll();
	await heartbeat();
	check(statePolls === 0 && heartbeats === 1, 'in solitaria solo la richiesta di presenza');
	onlineCount = 2;
	await heartbeat();
	await fastPoll();
	check(statePolls === 2 && heartbeats === 2, 'aggiornamento della chat ripreso con due giocatori');
	onlineCount = 1;
	await heartbeat();
	await fastPoll();
	check(statePolls === 3 && heartbeats === 3, 'aggiornamento rapido sospeso tornando in solitaria');
	window.fetch = fetchBeforePolling;
	actorSelect.value = 'Brenn';
	actorSelect.dispatchEvent(new Event('change'));
	await refresh(true);
	check(actorSelect.value === 'Brenn', 'scelta mantenuta dopo il refresh');
	await dice.onclick();
	await refresh(true);
	check(dice.textContent === 'PG' && dice.getAttribute('aria-pressed') === 'true', 'dado giocatore anche in Ironsworn manuale');
	check(dicePopups.length === 0 && !manualDiceDialog.open, 'nessuna finestra cambiando modalità Ironsworn');
	window.open = originalOpen;
	const waitForDice = async () => {
	  for (let i = 0; i < 100 && !manualDiceDialog.open; i++) await new Promise(resolve => setTimeout(resolve, 20));
	  check(manualDiceDialog.open, 'apertura della finestra tiro manuale');
	  return [...manualDiceDialog.querySelectorAll('input')];
	};
	document.getElementById('action').value = 'Testo da conservare';
	let accepted = document.querySelector('.accept-suggestion').onclick();
	let values = await waitForDice();
	check(values.map(input => input.max).join(',') === '6,10,10', 'dado azione e due dadi sfida');
	check(document.getElementById('manualDiceActor').textContent === 'Brenn', 'tiro del personaggio selezionato');
	document.getElementById('manualDiceCancel').click();
	await accepted;
	check(document.querySelector('.accept-suggestion'), 'annullamento senza eseguire la proposta');
	accepted = document.querySelector('.accept-suggestion').onclick();
	values = await waitForDice();
	[6, 3, 5].forEach((value, i) => { values[i].value = value; });
	manualDiceDialog.querySelector('button[type="submit"]').click();
	await accepted;
	check(document.getElementById('action').value === 'Testo da conservare', 'bozza conservata');
	check(document.getElementById('messages').textContent.includes('punteggio 7 vs 3 e 5'), 'dadi manuali nella cronaca');
	check(!document.body.classList.contains('inventory-open'), 'nessun drawer per la mossa suggerita');
	await dice.onclick();
	await refresh(true);
	check(dice.textContent === 'Auto' && !manualDiceDialog.open, 'ritorno ai tiri automatici Ironsworn');
	document.getElementById('action').value = 'Aela: /mossa face_danger edge';
	await sendAction();
	check(document.getElementById('messages').textContent.includes('Face Danger'), 'esito della mossa digitata nella cronaca');
	check(!document.body.classList.contains('inventory-open'), 'nessun drawer per il comando con prefisso');
	document.getElementById('commandsBtn').click();
	const shortcuts = Array.from(document.querySelectorAll('.command-shortcut'));
	check(shortcuts.some(button => button.textContent.startsWith('/mossa ')), 'comandi Ironsworn');
	check(['/inventario', '/zaino'].every(command => shortcuts.some(button => button.textContent === command)), 'comandi inventario Ironsworn');
	check(!shortcuts.some(button => button.textContent.startsWith('/torcia')), 'comandi BECMI esclusi');
	shortcuts.find(button => button.textContent === '/scheda').click();
	await sendAction();
	check(document.getElementById('inventoryTitle').textContent.includes('Brenn'), 'comando inviato per il personaggio selezionato');
	check(document.querySelectorAll('#inventoryContent [data-stat-icon]').length === 5, 'icone anche nella scheda aperta dal comando');
	closeInventory();
	document.getElementById('action').value = 'Aela: /scheda';
	await sendAction();
	check(document.getElementById('inventoryTitle').textContent.includes('Aela'), 'prefisso esplicito prioritario sul selettore');
	check(actorSelect.value === 'Brenn', 'il prefisso vale per il singolo invio');
	closeInventory();
	document.getElementById('newCharBtn').click();
	check(document.getElementById('charEngineLabel').textContent === 'Ironsworn' && !document.getElementById('ironswornCharFields').hidden, 'creazione Ironsworn');
	const creationIcons = [...document.querySelectorAll('#ironswornStats [data-stat-icon]')];
	check(creationIcons.length === 5 && sheetIcons.every(icon => creationIcons.some(
	  item => item.dataset.statIcon === icon.dataset.statIcon && item.textContent === icon.textContent)), 'stesse cinque icone in creazione e scheda');
	const assetSelect = document.querySelector('.ironsworn-asset');
	const hound = assetSelect.querySelector('option[value="companion/hound"]');
	const archer = assetSelect.querySelector('option[value="combat_talent/archer"]');
	check(hound.textContent === 'Hound — Il tuo cane è il tuo compagno fedele.', 'descrizione italiana del compagno nell’opzione');
	check(archer.textContent.startsWith('Archer — Quando Ottieni un vantaggio'), 'descrizione italiana del talento');
	assetSelect.value = hound.value;
	assetSelect.dispatchEvent(new Event('change'));
	check(assetSelect.nextElementSibling.textContent === 'Il tuo cane è il tuo compagno fedele.', 'descrizione italiana dell’asset selezionato');
	document.getElementById('characterDialog').close();
	document.getElementById('newBtn').click();
	check(document.getElementById('advEngine').value === 'ironsworn', 'avventura nuova Ironsworn');
	check(document.getElementById('advMode').offsetWidth > 0, 'scelta del lancio nella creazione Ironsworn');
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
	check(state.my_characters.some(character => character.nome === 'Viandante'), 'personaggio visibile dopo il salvataggio');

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
    '<script src="/javascript/app.js',
    '<script>const pollingTimers = new Map(); window.setInterval = (callback, delay) => pollingTimers.set(delay, callback);</script>'
    '<script src="/javascript/app.js'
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

