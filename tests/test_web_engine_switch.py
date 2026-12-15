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
web.DB.aggiungi_messaggio('iron-ui', 'model', 'Cronaca Ironsworn, digita `/mossa gather_information wits`.')
web.AUTH_STORE.add_adventure_owner(owner['id'], 'iron-ui')
web.AUTH_STORE.add_member(owner['id'], 'iron-ui')
web.AUTH_STORE.add_member(guest['id'], 'iron-ui')
web.AUTH_STORE.create_session(owner['id'])
def fake_gemini(story, *args, **kwargs):
    action = story[-1]["parts"][0]["text"]
    if action.endswith("Propongo un voto di prova."):
        return "Una proposta.\n[AZIONE PROPOSTA: /traccia voto pericoloso Unire il villaggio]"
    if action.endswith("Ho fatto un passo decisivo."):
        tracks = web.safe_adventures()['iron-ui']['stato_dungeon']['ironsworn']['tracce']
        track = next(t for t in tracks if t['nome'] == 'Unire il villaggio')
        return f"Un traguardo.\n[AZIONE PROPOSTA: /segna {track['id']}]"
    return "Inizia una nuova avventura."

web.game.chiama_gemini = fake_gemini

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
	check(suggestedIcon && document.querySelector('.accept-suggestion').ariaLabel.includes('Ingegno'), 'icona Ingegno nella mossa proposta');
	check(!document.getElementById('editPartyBtn').hidden, 'matita per il creatore Ironsworn');
	document.querySelector('#party .character-sheet[data-character="Aela"]').click();
	const sheetIcons = [...document.querySelectorAll('#inventoryContent [data-stat-icon]')];
	check(sheetIcons.length === 5 && new Set(sheetIcons.map(icon => icon.textContent)).size === 5, 'cinque icone nella scheda Ironsworn');
	check(sheetIcons.find(icon => icon.dataset.statIcon === 'wits').textContent === suggestedIcon.textContent, 'stessa icona nella proposta e nella scheda');
	check(document.querySelector('#inventoryContent [data-stat-icon="edge"]').closest('div').querySelector('dd').textContent === '3', 'valore di Scatto nella scheda');
	closeInventory();
	document.querySelector('#party .inventory-button[data-character="Aela"]').click();
	check(document.getElementById('inventoryContent').textContent.includes('Inventario vuoto'), 'inventario Ironsworn');
	closeInventory();
	check(document.querySelector('.adv.active')?.dataset.id === 'iron-ui', 'selezione Ironsworn');
	check(actorSelect.value === '', 'Gruppo predefinito con più personaggi che utenti online');
	check(state.adventures.find(item => item.id === 'iron-ui').online_member_count === 1,
	  'presenza: esclude i membri offline e conta una volta sola chi ha più sessioni');
	check(Array.from(actorSelect.options, option => option.textContent).join(',') === 'Gruppo,Aela,Brenn', 'Gruppo prima dei propri personaggi');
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
	let diceInputs = await waitForDice();
	check(diceInputs.map(input => input.max).join(',') === '6,10,10', 'dado azione e due dadi sfida');
	check(document.getElementById('manualDiceActor').textContent === 'Brenn', 'tiro del personaggio selezionato');
	document.getElementById('manualDiceCancel').click();
	await accepted;
	check(document.querySelector('.accept-suggestion'), 'annullamento senza eseguire la proposta');
	accepted = document.querySelector('.accept-suggestion').onclick();
	diceInputs = await waitForDice();
	[6, 3, 5].forEach((value, i) => { diceInputs[i].value = value; });
	manualDiceDialog.querySelector('button[type="submit"]').click();
	await accepted;
	check(document.getElementById('action').value === 'Testo da conservare', 'bozza conservata');
	check(document.getElementById('messages').textContent.includes('punteggio 7 contro dadi sfida 3 e 5'), 'dadi manuali nella cronaca');
	check(!document.body.classList.contains('inventory-open'), 'nessun drawer per la mossa suggerita');
	await dice.onclick();
	await refresh(true);
	check(dice.textContent === 'Auto' && !manualDiceDialog.open, 'ritorno ai tiri automatici Ironsworn');
	document.getElementById('action').value = 'Aela: /mossa gather_information wits';
	await sendAction();
	if (document.body.classList.contains('inventory-open')) {
	  check(document.getElementById('inventoryTitle').textContent === 'Scelta di «Raccogli Informazioni»',
	    'il fallimento del tiro automatico apre Paga il Prezzo');
	  const price = document.querySelector('#inventoryContent details form');
	  check(price, 'conseguenza narrativa disponibile nel drawer');
	  await price.onsubmit(new Event('submit', {cancelable:true}));
	}
	check(document.getElementById('messages').textContent.includes('Raccogli Informazioni'), 'esito della mossa digitata nella cronaca');
	check(!document.body.classList.contains('inventory-open'), 'nessun drawer per il comando con prefisso');
	document.getElementById('commandsBtn').click();
	const shortcuts = Array.from(document.querySelectorAll('.command-shortcut'));
	check(shortcuts.some(button => button.textContent.startsWith('/mossa ')), 'comandi Ironsworn');
	check(['/giuramento ', '/esitogiuramento '].every(command => shortcuts.some(button => button.textContent.startsWith(command))),
	  'nuovi comandi del giuramento nel menu');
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
	document.querySelector('#party .inventory-button[data-character="Aela"]').click();
	const ironEdit = {adventure_id:'iron-ui', character:'Aela'};
	const {values: ironValues} = await api('/api/adventure/character-edit', {...ironEdit, operation:'load'});
	await api('/api/adventure/character-edit', {...ironEdit, operation:'save', baseline:ironValues,
	  changes:{inventario:['Lanterna Ironsworn']}});
	await heartbeat();
	check(document.body.classList.contains('inventory-open') &&
	  document.getElementById('inventoryContent').textContent.includes('Lanterna Ironsworn'),
	  'il heartbeat aggiorna l’inventario Ironsworn già aperto');
	closeInventory();
	const trackInput = document.getElementById('action');
	trackInput.value = '/traccia voto pericoloso Recuperare la mappa /segna Recuperare la mappa';
	await sendAction();
	check(document.getElementById('output').textContent.includes('un comando alla volta'), 'rifiuta due comandi incollati insieme');
	trackInput.value = '/tracce';
	await sendAction();
	check(document.getElementById('inventoryContent').textContent.includes('Nessuna traccia'), 'nessuna traccia dal comando rifiutato');
	closeInventory();
	trackInput.value = '/traccia viaggio pericoloso Verso il faro';
	await sendAction();
	trackInput.value = '/traccia voto pericoloso Recuperare la mappa';
	await sendAction();
	const trackPanel = document.getElementById('inventoryContent');
	check(trackPanel.querySelector('strong').textContent === 'Recuperare la mappa' && trackPanel.textContent.includes('0/10'), 'titolo e progresso della traccia');
	check([...trackPanel.querySelectorAll('button')].some(button => button.textContent === 'Completa il giuramento'),
	  'tiro di completamento disponibile anche con progresso basso');
	const fetchBeforeProgress = window.fetch;
	window.fetch = (url, options) => url === '/api/action'
	  ? Promise.resolve(new Response(JSON.stringify({error:'Salvataggio non disponibile'}), {status:503}))
	  : fetchBeforeProgress(url, options);
	try {
	  await trackPanel.querySelector('button').onclick();
	  check(document.body.classList.contains('inventory-open'), 'pannello aperto se il salvataggio fallisce');
	} finally {
	  window.fetch = fetchBeforeProgress;
	}
	await trackPanel.querySelector('button').onclick();
	check(!document.body.classList.contains('inventory-open'), 'pannello chiuso dopo il salvataggio');
	check(document.getElementById('output').textContent ===
	  'Progresso registrato: giuramento · Recuperare la mappa (Pericoloso) 2/10', 'conferma con il progresso aggiornato');
	trackInput.value = '/tracce';
	await sendAction();
	check(trackPanel.textContent.includes('2/10'), 'progresso salvato');
	closeInventory();
	actorSelect.value = 'Aela';
	actorSelect.dispatchEvent(new Event('change'));
	const latestMessage = () => state.adventures.find(item => item.id === activeId).storia.at(-1).text;
	for (const [action, confirmation] of [
	  ['Propongo un voto di prova.', 'Traccia creata: giuramento · Unire il villaggio (Pericoloso) 0/10'],
	  ['Ho fatto un passo decisivo.', 'Progresso registrato: giuramento · Unire il villaggio (Pericoloso) 2/10'],
	]) {
	  trackInput.value = action;
	  await sendAction();
	  const proposal = document.querySelector('#messages .accept-suggestion');
	  const storyBefore = latestMessage();
	  const fetchBeforeConfirmation = window.fetch;
	  let actionRequests = 0;
	  window.fetch = (url, options) => {
	    if (url === '/api/action') actionRequests++;
	    return fetchBeforeConfirmation(url, options);
	  };
	  try {
	    proposal.click();
	    check(document.body.classList.contains('inventory-open') &&
	      latestMessage() === storyBefore && actionRequests === 0, 'aprire il drawer non salva la proposta');
	    trackPanel.querySelectorAll('button')[1].click();
	    check(!document.body.classList.contains('inventory-open') &&
	      latestMessage() === storyBefore && actionRequests === 0, 'annullare non modifica la cronaca');
	    proposal.click();
	    await trackPanel.querySelector('button').onclick();
	    check(actionRequests === 1 && latestMessage() === confirmation, 'conferma in cronaca dopo il salvataggio');
	  } finally {
	    window.fetch = fetchBeforeConfirmation;
	  }
	  closeInventory();
	}

	trackInput.value = 'Ho fatto un passo decisivo.';
	await sendAction();
	const duplicate = state.adventures.find(item => item.id === activeId).storia.at(-1).suggestion;
	document.querySelector('#messages .accept-suggestion').click();
	const reject = [...trackPanel.querySelectorAll('button')].find(button => button.textContent === 'Rifiuta proposta');
	await reject.onclick();
	check(!document.body.classList.contains('inventory-open') &&
	  !document.querySelector('#messages .accept-suggestion'), 'rifiutare chiude il drawer e scarta la proposta');
	check(latestMessage() ===
	  'Proposta di avanzamento rifiutata. Progresso attuale: giuramento · Unire il villaggio (Pericoloso) 2/10',
	  'il rifiuto mostra il valore salvato, senza ripetere l’avanzamento');
	let rejectedStatus;
	try {
	  await api('/api/action', {adventure_id:activeId, actor:'Aela', action:duplicate.action, suggestion_id:duplicate.id});
	} catch (error) {
	  rejectedStatus = error.status;
	}
	check(rejectedStatus === 409, 'la proposta rifiutata non può più essere approvata');

	trackInput.value = '/traccia viaggio pericoloso Verso il villaggio';
	await sendAction();
	trackInput.value = '/tracce';
	await sendAction();
	const trackGroups = [...trackPanel.querySelectorAll('.progress-track-group')];
	const namesByGroup = trackGroups.map(
	  group => [...group.querySelectorAll('strong')].map(name => name.textContent));
	check(trackGroups.map(group => group.querySelector('h3').textContent).join('|') === 'Giuramenti|Altre tracce',
	  'giuramenti in alto e altre tracce in una sezione separata');
	check(JSON.stringify(namesByGroup) === JSON.stringify([
	  ['Recuperare la mappa', 'Unire il villaggio'], ['Verso il faro', 'Verso il villaggio']
	]), 'ordine di creazione conservato in entrambe le sezioni');
	closeInventory();

	document.getElementById('newCharBtn').click();
	check(document.getElementById('charEngineLabel').textContent === 'Ironsworn' && !document.getElementById('ironswornCharFields').hidden, 'creazione Ironsworn');
	const creationIcons = [...document.querySelectorAll('#ironswornStats [data-stat-icon]')];
	check(creationIcons.length === 5 && sheetIcons.every(icon => creationIcons.some(
	  item => item.dataset.statIcon === icon.dataset.statIcon && item.textContent === icon.textContent)), 'stesse cinque icone in creazione e scheda');
	const assetSelect = document.querySelector('.ironsworn-asset');
	const hound = assetSelect.querySelector('option[value="companion/hound"]');
	const archer = assetSelect.querySelector('option[value="combat_talent/archer"]');
	check(hound.textContent === 'Segugio — Il tuo cane è il tuo compagno fedele.', 'nome e descrizione italiani del compagno');
	check(archer.textContent.startsWith('Arciere — Quando ti procuri un vantaggio'), 'nome e descrizione italiani del talento');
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
	check(backgroundRequests[0] === '/api/presence' && backgroundRequests[1]?.startsWith('/api/state?revision='),
          'in solitario controlla presenza e revisione della partita durante il heartbeat');
        backgroundRequests.splice(1);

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
import sys
sys.path.insert(0, 'tests')
from web_browser_test_helper import run_browser_scenario
try:
    run_browser_scenario(web, web_handler, os.environ['TEST_BROWSER'])
finally:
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

