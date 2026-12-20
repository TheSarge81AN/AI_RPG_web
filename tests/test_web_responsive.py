import re
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_web_engine_switch import browser_path


SCENARIO = r'''
import os
import subprocess
import tempfile
import threading
import web_py.web_main as web

from IRONSWORN import ironsworn_personaggio as pgmod

owner = web.AUTH_STORE.authenticate('owner', 'Owner-password-123')
_, becmi_hero = web.game.normalizza_personaggio_json('Thorin', {})
web.DB.salva_personaggio(becmi_hero)
web.AUTH_STORE.claim_character(owner['id'], 'Thorin')
for suffix in ('wide', 'mobile'):
    name = 'Aela ' + suffix
    hero = pgmod.crea_personaggio(name, {'edge':3, 'heart':2, 'iron':2, 'shadow':1, 'wits':1},
                                  ['path/alchemist', 'combat_talent/archer', 'companion/hound'])
    hero['slancio'] = 9
    hero['xp_guadagnata'] = 6
    pgmod.abilita_abilita(hero, 'combat_talent/archer', 2)
    pgmod.abilita_abilita(hero, 'combat_talent/archer', 1)
    if suffix == 'mobile':
        pgmod.condividi_provviste([hero], 1)  # L’ultima Provvista verrà spesa con Affronta un Pericolo.
    hero['indicatori']['spirit'] = 1
    web.IRONSWORN_DB.crea(hero, owner['id'])
    adventure_id = 'momentum-' + suffix
    web.DB.salva_metadati_avventura({
        'id': adventure_id, 'titolo': 'Prova Slancio ' + suffix, 'eroe': name, 'party': [name],
        'storia': [], 'stato_dungeon': {'motore': 'ironsworn', 'modalita_tiri_ironsworn': 'interattiva'},
    })
    web.AUTH_STORE.add_adventure_owner(owner['id'], adventure_id)
    web.AUTH_STORE.add_member(owner['id'], adventure_id)
    becmi_id = 'becmi-' + suffix
    web.DB.salva_metadati_avventura({
        'id': becmi_id, 'titolo': 'Prova BECMI ' + suffix, 'eroe': 'Thorin', 'party': ['Thorin'],
        'storia': [], 'stato_dungeon': {'modalita_gioco': 'interattiva'},
    })
    web.AUTH_STORE.add_adventure_owner(owner['id'], becmi_id)
    web.AUTH_STORE.add_member(owner['id'], becmi_id)

interruzioni = {}
def fake_gemini(story, *args, **kwargs):
    action = story[-1]['parts'][0]['text']
    if action.endswith('le orme.'):
        interruzioni[action] = interruzioni.get(action, 0) + 1
        if interruzioni[action] <= 2:
            raise TimeoutError('dettaglio riservato')
    if action.endswith('Osservo il bivio.'):
        return ('Vedi due corridoi.\n[SCELTA GIOCATORE: Imbocco il corridoio a sinistra.]\n'
                '[SCELTA GIOCATORE: Imbocco il corridoio a destra.]')
    if action.endswith('Imbocco il corridoio a destra.'):
        return 'Il corridoio porta a una scala.'
    if action.endswith('Cerco una trappola sulla scala.'):
        return ('[CHIAMATA DADO: Thorin - Tira 1d6 per cercare]\n'
                '[SCELTA GIOCATORE: Salgo.][SCELTA GIOCATORE: Torno al bivio.]')
    return 'Esito definitivo narrato.'

web.game.chiama_gemini = fake_gemini

script = """
(async () => {
  if (window !== window.top) return;
  const check = (condition, message) => { if (!condition) throw new Error(message); };
  async function checkBecmiChoices(doc, adventureId) {
	const byId = id => doc.getElementById(id);
	const page = doc.defaultView;
	doc.querySelector('input[name="engineMode"][value="dnd"]').click();
	page.selectAdventure(adventureId);
	const submit = async action => {
	  byId('action').value = action;
	  await byId('sendBtn').onclick();
	};
	const story = byId('messages');
	const content = byId('inventoryContent');
	const resume = byId('dangerResumptions');
	await submit('Osservo il bivio.');
	check(byId('inventoryTitle').textContent === 'Come procedi?' &&
	  doc.body.classList.contains('inventory-open'), 'drawer BECMI automatico');
	const panel = byId('inventoryPanel').getBoundingClientRect();
	check(panel.left >= 0 && panel.right <= doc.documentElement.clientWidth, 'drawer BECMI nel viewport');
	check(story.textContent.includes('Vedi due corridoi.') && !story.textContent.includes('SCELTA GIOCATORE'),
	  'opzioni BECMI separate dalla cronaca');
	check(!story.textContent.includes('Imbocco il corridoio'), 'nessuna azione giocata in anticipo');
	[...content.querySelectorAll('button')].find(button => button.textContent.includes('Scrivi')).click();
	check(doc.activeElement === byId('action') && !resume.hidden, 'azione libera e scelta riapribile');
	await submit('/dm Dove sono?');
	check(!doc.body.classList.contains('inventory-open') && !resume.hidden, 'scelta riapribile dopo una domanda al DM');
	await page.refresh();
	const choices = (await page.api('/api/state')).adventures.find(item => item.id === adventureId).becmi_choices;
	resume.querySelector('button').click();
	const right = [...content.querySelectorAll('button')].find(button => button.textContent.includes('destra'));
	await right.onclick();
	check(resume.hidden && !doc.body.classList.contains('inventory-open') &&
	  story.textContent.includes('Il corridoio porta a una scala.') &&
	  !story.textContent.includes('Imbocco il corridoio a sinistra.'), 'una sola scelta eseguita');
	try {
	  await page.api('/api/action', {adventure_id:adventureId, actor:'Thorin',
	    action:choices[0].action, suggestion_id:choices[0].id});
	  check(false, 'scelta scaduta accettata');
	} catch (error) {
	  check(error.status === 409, 'scelta scaduta respinta');
	}
	await submit('Cerco una trappola sulla scala.');
	check(resume.hidden && !doc.body.classList.contains('inventory-open') &&
	  story.textContent.includes('Tira 1d6'), 'un tiro richiesto mantiene il flusso dei dadi');
	await submit('/riposo');
	check(byId('inventoryTitle').textContent === 'Scegli il tipo di riposo' &&
	  content.querySelectorAll('button').length === 2, 'scelta del riposo');
	byId('inventoryClose').click();
  }
  function checkAdminLayout(doc) {
    const grid = doc.querySelector('.admin-main');
    const cards = [...grid.children];
    const width = doc.defaultView.innerWidth;
    const columns = width <= 700 ? 1 : width < 1280 ? 2 : 4;
    const rects = cards.map(card => card.getBoundingClientRect());
    check(cards.length === 4 && new Set(rects.map(r => r.left)).size === columns, 'colonne amministrazione ' + width);
    check(Math.abs(rects[0].left - (doc.documentElement.clientWidth - rects[columns - 1].right)) <= 1,
      'margini amministrazione simmetrici ' + width);
    check(grid.querySelector('#adminUsers .admin-user-row'), 'account di prova presente');
    for (const [i, card] of cards.entries()) {
      check(card.scrollWidth <= card.clientWidth + 1, 'contenuto fuori dal pannello ' + i + ' a ' + width);
      for (const el of card.querySelectorAll('button,input,select')) {
        const rect = el.getBoundingClientRect();
        if (rect.width) check(rect.left >= rects[i].left && rect.right <= rects[i].right,
          'controllo fuori dal pannello ' + i + ' a ' + width);
      }
      if (columns === 1 && i) check(Math.abs(rects[i].top - rects[i-1].bottom - 12) <= 1, 'spazio fra pannelli mobili');
    }
    const users = doc.getElementById('adminUsers');
    const height = cards[0].offsetHeight;
    users.hidden = true;
    check(cards[0].offsetHeight < height && cards[1].offsetHeight === Math.round(rects[1].height),
      'altezza indipendente dei pannelli ' + width);
    users.hidden = false;
  }
  async function checkAdvancement(doc, adventureId) {
	const byId = id => doc.getElementById(id);
	doc.defaultView.selectAdventure(adventureId);
	const arrow = doc.querySelector('#party .level-up-button');
	check(arrow, 'freccia per spendere gli XP accanto al nome');
	const name = arrow.dataset.character;
	const ownCard = () => [...byId('ironswornCharacterList').querySelectorAll('.hero')]
	  .find(card => card.querySelector('strong').textContent === name);
	check(!ownCard().textContent.includes('Alchimista +'), 'nessun segno prima di spendere XP');
	await arrow.onclick();
	const dialog = byId('ironswornAdvanceDialog');
	check(dialog.open && byId('ironswornAdvanceBalance').textContent === '2 XP disponibili', 'saldo XP nel popup');
	const bounds = dialog.getBoundingClientRect();
	check(bounds.left >= 0 && bounds.right <= doc.documentElement.clientWidth, 'popup XP nel viewport');
	const buy = byId('ironswornBuyAsset');
	buy.value = 'path/animal_kin';
	buy.onchange();
	check(byId('ironswornBuySubmit').disabled, 'un nuovo asset costa 3 XP');
	const asset = byId('ironswornUpgradeAsset');
	asset.value = 'path/alchemist';
	asset.onchange();
	const ability = byId('ironswornUpgradeAbility');
	check([...ability.options].map(o => o.value).join() === ',1,2', 'libera scelta delle abilità 2 e 3');
	check(![...asset.options].some(o => o.value === 'combat_talent/archer'), 'Arciere completo escluso dal menu');
	ability.value = '1';
	ability.onchange();
	const button = byId('ironswornUpgradeSubmit');
	check(!button.disabled && byId('ironswornUpgradeDescription').textContent.includes('due effetti per una singola dose'),
	  'descrizione italiana dell’abilità da sbloccare');
	await byId('ironswornAdvanceForm').onsubmit({preventDefault() {}, submitter:button});
	check(byId('ironswornAdvanceBalance').textContent === '0 XP disponibili' &&
	  byId('ironswornAdvanceMessage').textContent === 'Abilità sbloccata.', 'spesa confermata nel popup');
	byId('ironswornAdvanceClose').click();
	check(!doc.querySelector('#party .level-up-button'), 'freccia rimossa quando il saldo è esaurito');
	check(ownCard().textContent.includes('Alchimista +, Arciere ++, Segugio'), 'vantaggio sviluppato in I miei personaggi');
	doc.querySelector('#party .character-sheet').click();
	const sheet = byId('inventoryContent').textContent;
	check(sheet.includes('Alchimista +, Arciere ++, Segugio'), 'vantaggio sviluppato nella scheda');
	check(sheet.includes('Vantaggi e abilità') && sheet.includes('due effetti per una singola dose'),
	  'testo dell’abilità sbloccata nella scheda');
	const alchemist = [...byId('inventoryContent').querySelectorAll('details')].find(
	  details => details.querySelector(':scope > summary').textContent === 'Alchimista'
	);
	alchemist.querySelector(':scope > summary').click();
	check(alchemist.querySelectorAll(':scope > ul > li').length === 2, 'abilità attive subito visibili');
	const locked = alchemist.querySelector(':scope > details');
	check(locked.querySelector('summary').textContent === 'Abilità da sbloccare' && !locked.open,
	  'abilità da sbloccare in una sezione separata');
	locked.querySelector('summary').click();
	check(locked.open && locked.querySelector('li').textContent.includes('prepari un elisir'),
	  'testo dell’abilità da sbloccare consultabile');
	const bow = [...byId('inventoryContent').querySelectorAll('button')].filter(button => button.title.endsWith(' arco'));
	check(bow.length === 1 && bow[0].textContent.includes('Attacco normale con l’arco'),
	  'solo l’attacco consentito dall’iniziativa è visibile');
	check(!sheet.includes(bow[0].title), 'comando visibile nel tooltip');
	bow[0].click();
	check(byId('action').value === bow[0].title && doc.activeElement === byId('action'),
	  'comando di attacco normale inserito nella casella');
	byId('action').value = '';
	doc.querySelector('#party .character-sheet').click();
	const hunt = byId('inventoryContent').querySelector('button[title="/mossa rifornisciti cacciando"]');
	check(hunt && hunt.textContent === 'Rifornisciti cacciando', 'azione di caccia nella scheda');
	hunt.closest('details').open = true;
	hunt.click();
	if (adventureId.endsWith('mobile')) {
	  check(hunt.disabled && !byId('action').value && byId('inventoryContent').textContent.includes('Equipaggiarsi'),
	    'Impreparato blocca la caccia e mostra il rimedio');
	} else {
	  check(byId('action').value === hunt.title, 'comando di caccia pronto per l’invio');
	  byId('action').value = '';
	}
  }
  async function checkMomentum(doc, adventureId) {
	const page = doc.defaultView;
	doc.querySelector('input[name="engineMode"][value="ironsworn"]').click();
	doc.querySelector('.adv[data-id="' + adventureId + '"]').click();
	const action = doc.getElementById('action');
	action.focus();
	action.value = '/mossa clash iron';
	const send = doc.getElementById('sendBtn');
	const enter = modifiers => action.dispatchEvent(new page.KeyboardEvent('keydown', {
	  key:'Enter', bubbles:true, cancelable:true, ...modifiers,
	}));
	check(enter({}) && enter({shiftKey:true}), 'Invio e Maiusc+Invio lasciano al browser il ritorno a capo');
	check(action.enterKeyHint === 'enter' && !send.disabled, 'la tastiera suggerisce di andare a capo senza inviare');
	let submitted;
	if (page.matchMedia('(max-width: 700px)').matches) {
	  check(enter({ctrlKey:true}) && !send.disabled, 'in modalità mobile si invia solo con il pulsante');
	  submitted = send.onclick();
	} else {
	  const originalClick = send.onclick;
	  send.onclick = event => { submitted = originalClick(event); };
	  try {
	    check(!enter({ctrlKey:true, repeat:true}) && !submitted, 'la ripetizione del tasto non invia');
	    check(!enter({ctrlKey:true}) && submitted, 'Ctrl+Invio invia il messaggio da desktop');
	  } finally {
	    send.onclick = originalClick;
	  }
	}
	const dice = doc.getElementById('manualDiceDialog');
	for (let attempt = 0; attempt < 100 && !dice.open; attempt++) {
	  await new Promise(resolve => setTimeout(resolve, 20));
	}
	check(dice.open, 'finestra dadi manuali: ' + doc.getElementById('output').textContent);
	const configuredRoll = doc.getElementById('manualDiceRoll');
	check(configuredRoll.textContent === 'Lancia 1d6 + 2d10', 'lanciatore configurato per il tiro di Ironsworn');
	configuredRoll.click();
	check(dice.open && [...dice.querySelectorAll('input')].every(input => input.valueAsNumber >= 1 && input.validity.valid),
	  'dadi lanciati e valori pronti per la conferma');
	const fetchBeforeRoll = page.fetch;
	page.fetch = (url, options) => url.startsWith('/api/state')
	  ? Promise.reject(new TypeError('Connessione al polling non disponibile'))
	  : fetchBeforeRoll(url, options);
	try {
	  [...dice.querySelectorAll('input')].forEach((input, i) => { input.value = [1, 5, 8][i]; });
	  dice.querySelector('button[type="submit"]').click();
	  await submitted;
	  check(doc.body.classList.contains('inventory-open') &&
	    doc.getElementById('inventoryTitle').textContent === 'Scelta dello Slancio', 'drawer anche se il polling fallisce');
	  check(!doc.getElementById('messages').textContent.includes('Esito definitivo narrato.'), 'conseguenze ancora in sospeso');
	} finally {
	  page.fetch = fetchBeforeRoll;
	}
	const panel = doc.getElementById('inventoryPanel');
	await Promise.allSettled(panel.getAnimations().map(animation => animation.finished));
	const [burn, keep] = [...doc.getElementById('inventoryContent').querySelectorAll('button')];
	check(burn.textContent === 'Brucia Slancio' && keep.textContent === 'Mantieni il risultato', 'entrambe le opzioni disponibili');
	for (const button of [burn, keep]) {
	  const rect = button.getBoundingClientRect();
	  check(rect.width > 0 && rect.left >= 0 && rect.right <= doc.documentElement.clientWidth &&
	    rect.top >= panel.getBoundingClientRect().top && rect.bottom <= doc.documentElement.clientHeight + 1,
	    'pulsante Slancio nel viewport: ' + button.textContent);
	}
	await burn.onclick();
	check(doc.getElementById('inventoryTitle').textContent === 'Scelta di «Scontrati»' &&
	  doc.body.classList.contains('inventory-open'), 'scelta di combattimento dopo avere bruciato lo Slancio');
	check(!doc.getElementById('messages').textContent.includes('Esito definitivo narrato.'), 'il DM aspetta anche la scelta di combattimento');
	doc.getElementById('inventoryClose').click();
	await page.refresh(true);
	const resumeCombat = doc.getElementById('dangerResumptions').querySelector('button');
	check(resumeCombat?.textContent === 'Riprendi la scelta di combattimento', 'scelta di combattimento riapribile');
	await resumeCombat.onclick();
	const [gain, damage] = [...doc.getElementById('inventoryContent').querySelectorAll('button')];
	check(gain.textContent === 'Ottieni +1 Slancio' && damage.textContent === 'Infliggi +1 danno', 'opzioni di Scontrati in italiano');
	await damage.onclick();
	check(!doc.body.classList.contains('inventory-open') &&
	  doc.getElementById('messages').textContent.includes('Scelta di combattimento: Infliggi +1 danno.') &&
	  doc.getElementById('messages').textContent.includes('Esito definitivo narrato.'), 'bonus confermato e narrato');

	action.value = '/mosse';
	await page.sendAction();
	const menu = doc.querySelector('.ironsworn-moves');
	check(menu && !menu.textContent.includes('adventure/') && !menu.textContent.includes('/mossa'), 'catalogo senza codici');
	check(menu.scrollWidth <= menu.clientWidth + 1, 'catalogo nel viewport');
	const dangerButton = menu.querySelector('[aria-label="Invia · Affronta un Pericolo"]');
	check(dangerButton.disabled, 'richiede la statistica prima di tirare');
	const stat = menu.querySelector('[aria-label="Statistica · Affronta un Pericolo"]');
	stat.value = 'Ferro';
	stat.onchange();
	check(!dangerButton.disabled, 'mossa disponibile con Ferro');
	const danger = dangerButton.onclick();
	for (let attempt = 0; attempt < 100 && !dice.open; attempt++) {
	  await new Promise(resolve => setTimeout(resolve, 20));
	}
	check(dice.open, 'tiro di Affrontare il pericolo');
	[...dice.querySelectorAll('input')].forEach((input, i) => { input.value = [3, 3, 8][i]; });
	dice.querySelector('button[type="submit"]').click();
	await danger;
	check(doc.getElementById('inventoryTitle').textContent === 'Scegli il costo di «Affronta un Pericolo»' &&
	  doc.body.classList.contains('inventory-open'), 'drawer del costo');
	doc.getElementById('inventoryClose').click();
	await page.refresh(true);
	const resume = doc.getElementById('dangerResumptions');
	check(!resume.hidden && resume.querySelector('button').textContent === 'Scegli il costo del tiro', 'costo visibile dopo il ricaricamento dello stato');
	check(!doc.querySelector('.accept-suggestion'), 'nessuna mossa precedente mentre il costo è in sospeso');
	await resume.querySelector('button').onclick();
	check(doc.body.classList.contains('inventory-open'), 'riapertura dal pulsante');
	doc.getElementById('inventoryClose').click();
	action.value = '/costopericolo';
	await page.sendAction();
	check(doc.body.classList.contains('inventory-open'), 'riapertura dal comando digitato');
	const costs = [...doc.getElementById('inventoryContent').querySelectorAll('button')];
	const costText = doc.getElementById('inventoryContent').textContent;
	check(!costText.includes('/costopericolo') && !/[a-f0-9]{32}/i.test(costText), 'nessun comando o identificativo nel drawer');
	check(costs.length === 4 && costs[1].textContent.includes('Sopporta il Danno') &&
	  costs[2].textContent.includes('Sopporta lo Stress'), 'tutti i costi in italiano');
	await costs[3].onclick();
	check(!doc.body.classList.contains('inventory-open') && resume.hidden &&
	  doc.getElementById('messages').textContent.includes('Costo scelto: Sacrifica risorse'), 'costo registrato e drawer chiuso');
	doc.getElementById('commandsBtn').click();
	await [...doc.querySelectorAll('.command-shortcut')].find(b => b.textContent === '/mosse').onclick();
	const soggiorno = doc.querySelector('[aria-label="Invia · Soggiorna"]').onclick();
	for (let attempt = 0; attempt < 100 && !dice.open; attempt++) {
	  await new Promise(resolve => setTimeout(resolve, 20));
	}
	check(dice.open, 'tiro di Soggiorna');
	[...dice.querySelectorAll('input')].forEach((input, i) => { input.value = [5, 1, 9][i]; });
	dice.querySelector('button[type="submit"]').click();
	await soggiorno;
	check(doc.getElementById('inventoryTitle').textContent === 'Scelta di «Soggiorna»' &&
	  doc.body.classList.contains('inventory-open'), 'drawer di Soggiorna sul successo debole');
	doc.getElementById('inventoryClose').click();
	await page.refresh(true);
	await resume.querySelector('button').onclick();
	const socializza = [...doc.getElementById('inventoryContent').querySelectorAll('button')]
	  .find(button => button.textContent === 'Socializzare (+2 Spirito)');
	check(socializza, 'Socializzare disponibile dopo avere riaperto il drawer');
	await socializza.onclick();
	const conferma = [...doc.getElementById('inventoryContent').querySelectorAll('button')]
	  .find(button => button.textContent === 'Conferma i recuperi scelti');
	check(conferma, 'conferma del recupero o tiro aggiuntivo');
	await conferma.onclick();
	check(!doc.body.classList.contains('inventory-open') && resume.hidden &&
	  doc.getElementById('party').textContent.includes('Spirito 3/5'), 'Spirito aggiornato dopo la conferma');
  }
  async function checkCorrection(doc) {
    const page = doc.defaultView;
    const request = '/dm modifica la memoria, sono già in viaggio verso Valle Scura';
    await page.sendAction({action:request});
    const drawer = doc.getElementById('inventoryContent');
    const location = drawer.querySelector('input[name="luogo"]');
    check(location?.value === 'In viaggio verso Valle Scura', 'posizione proposta');
    check(location.getBoundingClientRect().right <= doc.documentElement.clientWidth, 'larghezza rettifica');
    drawer.querySelector('button.secondary').click();
    check(!doc.body.classList.contains('inventory-open'), 'annullamento rettifica');
    await page.sendAction({action:'/correggi'});
    check(!drawer.querySelector('input[name="luogo"]').value, 'annullamento senza modifiche');
    drawer.querySelector('input[name="luogo"]').value = 'Valico';
    await drawer.querySelector('form').onsubmit(new page.Event('submit', {cancelable:true}));
    check(!doc.body.classList.contains('inventory-open'), 'salvataggio rettifica ' + drawer.textContent);
    await page.sendAction({action:'/memoria'});
    check(drawer.textContent.includes('Valico'), 'memoria aggiornata');
    page.closeInventory();
    await page.sendAction({action:doc === document ? 'Osservo le orme.' : 'Seguo le orme.'});
    const resume = drawer.querySelector('[data-resume-narration]');
    check(resume && drawer.textContent.includes('in tempo') && !drawer.textContent.includes('riservato'),
          'interruzione ' + drawer.textContent);
    const sent = resume.onclick();
    check(resume.disabled && resume.textContent.includes('in corso'), 'ripresa in corso');
    await resume.onclick();
    await sent;
    check(!doc.body.classList.contains('inventory-open'), 'ripresa conclusa ' + drawer.textContent);
  }
  async function checkJourney(doc) {
    const page = doc.defaultView;
    page.closeInventory();
    const drawer = doc.getElementById('inventoryContent');
    const dice = doc.getElementById('manualDiceDialog');
    const endCombat = page.sendAction({action:'/mossa combat/battle iron'});
    for (let n = 0; n < 100 && !dice.open; n++) await new Promise(resolve => setTimeout(resolve, 20));
    check(dice.open, 'tiro per uscire dal combattimento');
    [...dice.querySelectorAll('input')].forEach((input, i) => { input.value = [6, 1, 2][i]; });
    dice.querySelector('button[type="submit"]').click();
    await endCombat;
    for (const action of ['/traccia viaggio problematico Costa', '/segna Costa 3', 'Osservo la Costa.']) {
      await page.sendAction({action});
      page.closeInventory();
    }
    const choice = doc.querySelector('.asia-decision');
    check(choice?.textContent.includes('Costa · 9/10'), 'proposta di arrivo ' + doc.getElementById('output').textContent);
    check(choice.scrollWidth <= choice.clientWidth + 1, 'larghezza proposta di arrivo');
    await choice.querySelector('.continue-suggestion').onclick();
    check(!doc.querySelector('.asia-decision') && doc.getElementById('messages').textContent.includes('Proseguo il viaggio'),
          'nessun tiro o ripetizione dopo il rinvio');
    await page.sendAction({action:'Osservo la Costa.'});
    const attempt = doc.querySelector('.asia-decision .accept-suggestion').onclick();
    for (let n = 0; n < 100 && !dice.open; n++) await new Promise(resolve => setTimeout(resolve, 20));
    check(dice.open && dice.querySelectorAll('input').length === 2, 'due dadi sfida per arrivo');
    [...dice.querySelectorAll('input')].forEach((input, i) => { input.value = [1, 10][i]; });
    dice.querySelector('button[type="submit"]').click();
    await attempt;
    await page.sendAction({action:'/memoria'});
    check(drawer.textContent.includes('luogo — Costa'), 'arrivo debole ' + drawer.textContent);
    page.closeInventory();
  }
  async function checkRecap(doc, adventureId, otherAdventureId) {
	const page = doc.defaultView;
	const recap = 'Mara ha visto i predoni partire.';
	doc.getElementById('commandsBtn').click();
	const shortcut = [...doc.querySelectorAll('.command-shortcut')].find(button => button.textContent.includes('/riassunto'));
	check(shortcut, 'comando riassunto nel menu');
	shortcut.click();
	const action = doc.getElementById('action');
	action.value += recap;
	page.selectAdventure(otherAdventureId);
	check(action.value === '', 'la bozza non passa nell’altra avventura');
	page.selectAdventure(adventureId);
	check(action.value === '/riassunto ' + recap, 'bozza ripristinata nella sua avventura');
	await page.sendAction();
	check(doc.getElementById('inventoryContent').textContent.includes('Riassunto salvato'), 'conferma del salvataggio');
	action.value = '/riassunto';
	await page.sendAction();
	check(doc.getElementById('inventoryContent').textContent === recap, 'riassunto salvato recuperabile');
	page.selectAdventure(otherAdventureId);
	check(!doc.body.classList.contains('inventory-open'), 'riassunto chiuso al cambio di avventura');
  }
  try {
	await new Promise(resolve => setTimeout(resolve, 300));
	const donationBox = document.getElementById('loginSponsorship');
	await loadLoginSponsorship();
	check(!donationBox.hidden && donationBox.getBoundingClientRect().top >=
	  document.getElementById('loginForm').getBoundingClientRect().bottom, 'donazioni sotto le credenziali');
	check(donationBox.getBoundingClientRect().right <= document.documentElement.clientWidth, 'box donazioni nel viewport');
	const login = await api('/api/login', {username:'owner', password:'Owner-password-123'});
	await showGame(login.user);
	await api('/api/admin/users', {operation:'create', username:'GiocatoreConNomeMoltoLungo123', password:'Test-account-123'});
	await openAdmin();
	checkAdminLayout(document);
	const selector = document.getElementById('adminProvider');
	const keyInput = document.getElementById('adminApiKey');
	check(selector.value === 'gemini', 'provider iniziale');
	selector.value = 'mistral';
	selector.onchange();
	keyInput.value = 'test-secret-mistral';
	await document.getElementById('saveApiKey').onclick();
	await loadAdmin();
	check(selector.value === 'mistral' && !keyInput.value, 'provider salvato senza mostrare la chiave');
	check(selector.getBoundingClientRect().right <= document.documentElement.clientWidth, 'provider nel viewport');
	selector.value = 'gemini';
	selector.onchange();
	await document.getElementById('saveApiKey').onclick();
	check((await api('/api/admin')).api_key.active === 'gemini', 'ritorno a Gemini senza sovrascrivere la chiave');
	const donations = document.getElementById('adminSponsorshipForm');
	const enabled = document.getElementById('adminSponsorshipEnabled');
	const oldImage = document.getElementById('adminSponsorshipPreview').src;
	check(enabled.checked && oldImage.startsWith('data:image/webp;'), 'impostazioni PayPal caricate');
	enabled.checked = false;
	await donations.onsubmit(new Event('submit'));
	await showLogin();
	await loadLoginSponsorship();
	check(donationBox.hidden, 'il box disabilitato scompare al login');
	await showGame(login.user);
	await openAdmin();
	enabled.checked = true;
	document.getElementById('adminSponsorshipUrl').value = 'https://paypal.me/ProgettoTest';
	const qrBytes = Uint8Array.from(atob(oldImage.split(',')[1]), character => character.charCodeAt(0));
	const transfer = new DataTransfer();
	transfer.items.add(new File([qrBytes], 'donazioni.webp', {type:'image/webp'}));
	document.getElementById('adminSponsorshipQr').files = transfer.files;
	await donations.onsubmit(new Event('submit'));
	await showLogin();
	await loadLoginSponsorship();
	check(!donationBox.hidden && document.getElementById('sponsorshipLink').href === 'https://paypal.me/ProgettoTest' &&
	  document.getElementById('sponsorshipQr').src === oldImage, 'link e QR aggiornati al login');
	await showGame(login.user);
	const messages = document.getElementById('messages');
	const longText = 'contenuto'.repeat(100);
	document.getElementById('partyAdventureTitle').textContent = longText;
	document.getElementById('currentUser').textContent = 'NomeUtente'.repeat(4);
	await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
	messages.innerHTML = '<div class="message model">' + longText + '<br>' + 'Altra riga<br>'.repeat(100) + '</div>';
	messages.style.scrollBehavior = 'auto';
	const root = document.documentElement;
	const dimensions = `viewport ${root.clientWidth}x${root.clientHeight}, documento ${root.scrollWidth}x${root.scrollHeight}`;
	const overflow = [...document.querySelectorAll('#gameView *')].filter(element => element.getBoundingClientRect().right > root.clientWidth + 1 && getComputedStyle(element).display !== 'none').map(element => `${element.id || element.className || element.tagName}:${Math.round(element.getBoundingClientRect().right)}:${getComputedStyle(element).position}`).slice(0,20).join(' ');
	check(root.scrollWidth <= root.clientWidth + 1, 'overflow orizzontale: ' + dimensions + ' ' + overflow);
	check(root.scrollHeight <= root.clientHeight + 1, 'overflow verticale: ' + dimensions + ' ' + overflow);
	check(messages.scrollWidth <= messages.clientWidth + 1, 'overflow della cronaca');
	check(messages.scrollHeight > messages.clientHeight, 'cronaca lunga non scorrevole');
	messages.scrollTop = messages.scrollHeight;
	check(messages.scrollTop > 0, 'impossibile scorrere la cronaca');
	for (const id of ['rulesBtn', 'logoutBtn', 'adminBtn']) {
	  const rect = document.getElementById(id).getBoundingClientRect();
	  check(rect.width > 0 && rect.left >= 0 && rect.right <= root.clientWidth, 'controllo intestazione fuori schermo: ' + id);
	}
	const action = document.getElementById('action').getBoundingClientRect();
	const send = document.getElementById('sendBtn').getBoundingClientRect();
	check(action.width >= 70 && action.left >= 0 && action.right <= root.clientWidth, 'casella azione fuori schermo');
	check(send.left >= 0 && send.right <= root.clientWidth && send.bottom <= root.clientHeight, 'pulsante invia fuori schermo');
	if (root.clientWidth <= 700) {
	  document.getElementById('sidebarToggle').click();
	  const sidebar = document.getElementById('sidebar');
	  const offenders = [...sidebar.querySelectorAll('*')].filter(e => e.scrollWidth > e.clientWidth + 1).map(e => `${e.id || e.className || e.tagName}:${e.scrollWidth}/${e.clientWidth}`).join(' ');
	  check(sidebar.scrollWidth <= sidebar.clientWidth + 1, `overflow del menu ${sidebar.scrollWidth}/${sidebar.clientWidth}: ${offenders}`);
	  check(document.body.classList.contains('sidebar-open'), 'menu mobile non aperto');
	  document.getElementById('sidebarBackdrop').click();
	  check(!document.body.classList.contains('sidebar-open'), 'menu mobile non chiuso');
	}
	if (root.clientWidth > 1000) {
	  const frame = document.createElement('iframe');
	  frame.style.cssText = 'position:fixed;left:0;top:0;width:320px;height:640px;border:0';
	  const loaded = new Promise(resolve => { frame.onload = resolve; });
	  frame.src = '/';
	  document.body.appendChild(frame);
	  await loaded;
	  await new Promise(resolve => setTimeout(resolve, 500));
	  const doc = frame.contentDocument;
	  const mobile = doc.documentElement;
	  check(!doc.getElementById('gameView').hidden, 'pagina mobile non caricata');
	  check(mobile.scrollWidth <= mobile.clientWidth + 1 && mobile.scrollHeight <= mobile.clientHeight + 1, `overflow a 320px: ${mobile.scrollWidth}x${mobile.scrollHeight}/${mobile.clientWidth}x${mobile.clientHeight}`);
	  const mobileAction = doc.getElementById('action').getBoundingClientRect();
	  const mobileSend = doc.getElementById('sendBtn').getBoundingClientRect();
	  check(mobileAction.width >= 70 && mobileSend.right <= mobile.clientWidth && mobileSend.bottom <= mobile.clientHeight, 'controlli non visibili a 320px');
	  for (const id of ['sidebarToggle', 'rulesBtn', 'logoutBtn', 'adminBtn']) {
		const rect = doc.getElementById(id).getBoundingClientRect();
		check(rect.width > 0 && rect.left >= 0 && rect.right <= mobile.clientWidth, 'intestazione a 320px: ' + id);
	  }
	  doc.getElementById('sidebarToggle').click();
	  check(doc.body.classList.contains('sidebar-open'), 'menu non aperto a 320px');
	  doc.getElementById('sidebarBackdrop').click();
	  await doc.defaultView.openAdmin();
	  checkAdminLayout(doc);
	  await doc.getElementById('adminBack').onclick();
	  await checkBecmiChoices(doc, 'becmi-mobile');
	  await checkMomentum(doc, 'momentum-mobile');
	  await checkCorrection(doc);
	  await checkRecap(doc, 'momentum-mobile', 'momentum-wide');
	  await checkAdvancement(doc, 'momentum-mobile');
	  await checkJourney(doc);
	  frame.remove();
	}
	await checkBecmiChoices(document, 'becmi-wide');
	await checkMomentum(document, 'momentum-wide');
	await checkCorrection(document);
	await checkRecap(document, 'momentum-wide', 'momentum-mobile');
	await checkAdvancement(document, 'momentum-wide');
	await checkJourney(document);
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
    '</body>',
    '<script>\n' + script + '\n</script>\n</body>'
)
import sys
sys.path.insert(0, 'tests')
from web_browser_test_helper import run_browser_scenario
try:
    run_browser_scenario(web, web_handler, os.environ['TEST_BROWSER'], ['--window-size=' + os.environ['TEST_WINDOW']])
finally:
    web.DB.chiudi()
'''


class TestWebResponsive(unittest.TestCase):
	def test_game_fits_viewport(self):
		browser = browser_path()
		if not browser:
			self.skipTest('Browser Chromium non disponibile')
		for size in ('1920,1080', '1445,768', '900,720', '700,720', '500,720'):
			with self.subTest(size=size), tempfile.TemporaryDirectory() as directory:
				Path(directory, 'utenti_web.json').write_text('{"users": []}', encoding='utf-8')
				env = os.environ.copy()
				env.pop('RENDER', None)
				env.pop('RENDER_SERVICE_ID', None)
				env.update(DND_DATA_DIR=directory, DB_LOCATION='local', WEB_USERNAME='owner',
						   DnD_USER_PASSWORD='Owner-password-123', GEMINI_API_KEY='fake-for-test',
						   TEST_BROWSER=browser, TEST_WINDOW=size)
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

