let state = null;
let activeId = null;
const selectedActors = new Map();
const actionDrafts = new Map();
let composerAdventureId = null;
let autoSelectAdventure = true;
let engineMode = 'dnd';
try {
  if (localStorage.getItem('dnd_web_engine') === 'ironsworn') engineMode = 'ironsworn';
} catch (error) {
  console.warn('Impossibile leggere la modalità salvata nel browser.', error);
}
let activeDiaryAdventureId = null;
let databaseActivityOperations = 0;
const PALETTE_NAMES = new Set(['red', 'forest', 'arcane', 'midnight']);
const IRONSWORN_STAT_ICONS = Object.freeze({edge:'⚡', heart:'♥', iron:'⚔', shadow:'☾', wits:'💡'});

function ironswornStatIcon(key) {
  if (!Object.hasOwn(IRONSWORN_STAT_ICONS, key)) return '';
  return `<span class="ironsworn-stat-icon" data-stat-icon="${key}" aria-hidden="true">${IRONSWORN_STAT_ICONS[key]}</span>`;
}

async function loadAppVersion() {
  const response = await fetch('/app.webmanifest', {cache:'no-cache'});
  if (!response.ok) throw new Error(`Caricamento manifest non riuscito (${response.status}).`);
  const manifest = await response.json();
  if (typeof manifest.version !== 'string' || !manifest.version.trim()) {
    throw new Error('Il manifest non contiene una versione valida.');
  }
  const version = manifest.version.trim();
  const versionLabel = document.getElementById('appVersion');
  versionLabel.textContent = `v${version}`;
  versionLabel.setAttribute('aria-label', `Versione ${version}`);
}

loadAppVersion().catch(error => console.warn('Impossibile caricare la versione dal manifest.', error));

if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/service-worker.js').catch(error => {
      console.warn('Registrazione service worker non riuscita.', error);
    });
  });
}

function applyPalette(palette, persist = true) {
  const selected = PALETTE_NAMES.has(palette) ? palette : 'red';
  document.body.dataset.palette = selected;
  document.querySelectorAll('.palette-select').forEach(select => { select.value = selected; });
  const themeColors = {red:'#9c1c20', forest:'#24664f', arcane:'#68469b', midnight:'#111820'};
  document.querySelector('meta[name="theme-color"]').content = themeColors[selected];
  if (persist) {
    try {
      localStorage.setItem('dnd_web_palette', selected);
    } catch (error) {
      console.warn('Impossibile salvare la palette in questo browser.', error);
      document.getElementById('output').textContent = 'Palette applicata, ma non salvata nel browser.';
    }
  }
}

try {
  applyPalette(localStorage.getItem('dnd_web_palette') || 'red', false);
} catch (error) {
  console.warn('Impossibile leggere la palette salvata nel browser.', error);
  applyPalette('red', false);
}
document.querySelectorAll('.palette-select').forEach(select => {
  select.addEventListener('change', () => applyPalette(select.value));
});

function setDatabaseActivity(active) {
  databaseActivityOperations = Math.max(0, databaseActivityOperations + (active ? 1 : -1));
  const indicator = document.getElementById('databaseSavingIndicator');
  indicator.hidden = databaseActivityOperations === 0;
  indicator.setAttribute('aria-hidden', String(indicator.hidden));
}

const COMMON_COMMANDS = [
  {label:'/dm [messaggio]', value:'/dm ', description:'Invia una domanda o correzione direttamente al DM, anche su più righe, senza consumare un turno.'},
  {label:'/info [messaggio]', value:'/info ', description:'Alias di /dm.'},
  {label:'/memoria', value:'/memoria', description:'Consulta la scena, i legami, gli indizi e gli eventi ricordati dal DM.'},
  {label:'/riassunto [testo]', value:'/riassunto ', description:'Mostra il riepilogo di questa avventura. Il proprietario può salvare un nuovo testo per il DM.'},
  {label:'/riassunto --aggiorna', value:'/riassunto --aggiorna', description:'Integra nel riassunto gli ultimi eventi. Disponibile per il proprietario dell’avventura.'},
];
const BECMI_COMMANDS = [
  ...COMMON_COMMANDS,
  {label:'/help', value:'/help', description:'Mostra la guida rapida.'},
  {label:'/help pdf', value:'/help pdf', description:'Genera il manuale comandi PDF.'},
  {label:'/inventario', value:'/inventario ', description:'Scrivi /inventario Nome (senza parentesi) o /inventario party.'},
  {label:'/livello', value:'/livello', description:'Verifica e applica gli avanzamenti dovuti per PE senza consumare un turno.'},
  {label:'/magia', value:'/magia', spellCommand:true, description:'Mostra slot e incantesimi preparati e appresi.'},
  {label:'/catalogo [personaggio]', value:'/catalogo ', description:'Mostra il catalogo generale della classe, anche per incantesimi non appresi.'},
  {label:'/memorizza', value:'/memorizza', description:'Scegli un incantesimo da preparare o sostituire.'},
  {label:'/lancia', value:'/lancia', description:'Scegli un incantesimo preparato e indica il bersaglio, se serve.'},
  {label:'/riposo', value:'/riposo', description:'Scegli il tipo di riposo.'},
  {label:'/riposo lungo', value:'/riposo lungo', description:'Applica una notte di riposo al party.'},
  {label:'/riposo breve', value:'/riposo breve', description:'Applica una pausa BECMI; per il riposo breve 5e usa /regola.'},
  {label:'/torcia [on|off|auto]', value:'/torcia ', description:'Gestisce torce; completa con on, off o auto.'},
  {label:'/ambiente [tipo]', value:'/ambiente ', description:'Imposta taverna, citta, dungeon o auto.'},
  {label:'/incontri [frequenza]', value:'/incontri ', description:'Usa raro, normale, frequente oppure off.'},
  {label:'/modalita [tipo]', value:'/modalita ', description:'Usa interattiva o classica.'},
  {label:'/regola', value:'/regola help', description:'Mostra e applica le regole deterministiche selezionate per l’avventura.'},
  {label:'/scheda pdf', value:'/scheda pdf', description:'Esporta la scheda del primo eroe del party.'},
  {label:'/esporta', value:'/esporta', description:'Esporta la cronaca della campagna.'},
  {label:'/esporta mappa', value:'/esporta mappa', description:'Esporta la mappa tattica PDF.'},
  {label:'/esporta scheda', value:'/esporta scheda', description:'Scarica le schede PDF del party, in ZIP se sono più di una.'},
  {label:'/suoni [test|prova]', value:'/suoni ', description:'Attiva/disattiva gli effetti o prova i suoni.'},
];
const IRONSWORN_COMMANDS = [
  ...COMMON_COMMANDS,
  {label:'/help', value:'/help', description:'Mostra la guida ai comandi Ironsworn.'},
  {label:'/scheda', value:'/scheda', description:'Mostra la scheda del personaggio selezionato.'},
  {label:'/modalita [tipo]', value:'/modalita ', description:'Usa interattiva per i tiri manuali o classica per i tiri automatici.'},
  {label:'/inventario', value:'/inventario', description:'Mostra l’equipaggiamento del personaggio selezionato.'},
  {label:'/zaino', value:'/zaino', description:'Mostra lo stesso inventario di /inventario.'},
  {label:'/mosse', value:'/mosse', description:'Elenca le mosse disponibili.'},
  {label:'/mossa [nome] [statistica]', value:'/mossa ', description:'Esegui una mossa del personaggio selezionato.'},
  {label:'/mossa Intraprendi un Viaggio con-legame', value:'/mossa Intraprendi un Viaggio ingegno con-legame', description:'Solo alla partenza da una comunità con cui hai un legame. Aggiungi +1 al primo tiro.'},
  {label:'/slancio', value:'/slancio', description:'Riprendi la scelta sul tiro in sospeso.'},
  {label:'/costopericolo', value:'/costopericolo', description:'Riprendi la scelta del costo di «Affronta un Pericolo».'},
  {label:'/sceltacombattimento', value:'/sceltacombattimento', description:'Riprendi la scelta di combattimento in sospeso.'},
  {label:'/sceltasoggiorno', value:'/sceltasoggiorno', description:'Riprendi la scelta di recupero di Soggiorna.'},
  {label:'/correggi', value:'/correggi', description:'Rettifica posizione, presenti e indicatori. Solo per il creatore.'},
  {label:'/riprendi', value:'/riprendi', description:'Riprendi la narrazione senza ripetere l’azione o il tiro.'},
  {label:'/sceltamossa', value:'/sceltamossa', description:'Riprendi una scelta dopo il tiro.'},
  {label:'/stress [n]', value:'/stress ', description:'Sopporta lo Stress con il personaggio selezionato.'},
  {label:'/prezzo', value:'/prezzo', description:'Scegli come risolvere Paga il Prezzo.'},
  {label:'/oracolo [tabella]', value:'/oracolo ', description:'Tira su una tabella dell’oracolo.'},
  {label:'/si [probabilità]', value:'/si ', description:'Chiedi un responso sì o no all’oracolo.'},
  {label:'/giuramento [grado] [testo]', value:'/giuramento ', description:'Fai un giuramento di ferro con il personaggio selezionato.'},
  {label:'/traccia [tipo] [grado] [nome]', value:'/traccia ', description:'Crea una traccia di progresso.'},
  {label:'/tracce', value:'/tracce', description:'Elenca le tracce di progresso.'},
  {label:'/segna [traccia] [n]', value:'/segna ', description:'Segna il progresso su una traccia.'},
  {label:'/completa [traccia] [mossa]', value:'/completa ', description:'Esegui un tiro di progresso.'},
  {label:'/esitogiuramento [traccia] [scelta]', value:'/esitogiuramento ', description:'Rinnova il giuramento o rinuncia dopo un fallimento.'},
  {label:'/danno [n]', value:'/danno ', description:'Applica danno al personaggio selezionato.'},
  {label:'/morte', value:'/morte', description:'Dichiara la morte del personaggio selezionato.'},
];

function setSidebarOpen(open) {
  document.body.classList.toggle('sidebar-open', open);
  document.getElementById('sidebarToggle').setAttribute('aria-expanded', String(open));
}

function closeSidebar() { setSidebarOpen(false); }

const firstGame = document.getElementById('firstGameTutorial');
const firstGameNext = document.getElementById('firstGameNext');
const firstGameSkip = document.getElementById('firstGameSkip');
const mobileSidebar = window.matchMedia('(max-width: 700px)');
let firstGameStep = 'guide';
let firstGameDismissed = false;
let firstGameTarget = null;
const firstGameSteps = {
  guide: ['rulesBtn', 'Il pulsante ? in alto accanto a Esci apre la guida alle regole.'],
  menu: ['sidebarToggle', 'Tocca ☰ in alto a sinistra per aprire il menu.'],
  engine: ['engineSwitch', 'Nel menu scegli BECMI o Ironsworn. La scelta determina quali personaggi e avventure puoi usare.'],
  character: ['newCharBtn', 'Apri Nuovo personaggio, compila la scheda e premi Crea.'],
  adventure: ['adventuresPanel', 'Crea una Nuova avventura o seleziona una sessione attiva in Avventure e premi Unisciti.'],
};

function renderFirstGame() {
  firstGameTarget?.classList.remove('first-game-target');
  firstGameTarget = null;
  firstGame.hidden = !state || firstGameDismissed || state.user.first_adventure_started ||
    state.user.first_game_tutorial_hidden;
  if (firstGame.hidden) return;
  if (!mobileSidebar.matches && firstGameStep === 'menu') firstGameStep = 'engine';
  const [id, instruction] = firstGameSteps[firstGameStep];
  const hasCharacter = charactersForEngine(engineMode).length > 0;
  let text = instruction;
  if (firstGameStep === 'character' && hasCharacter) {
    text = 'Hai già un personaggio per questo modulo. Puoi usarlo o crearne un altro dal menu.';
  }
  if (firstGameStep === 'adventure') {
    text += mobileSidebar.matches
      ? ' In partita, chiudi il menu laterale e tocca «Com.» accanto alla casella del messaggio per vedere i comandi.'
      : ' In partita, premi «Comandi» accanto alla casella del messaggio per vedere le opzioni disponibili.';
  }
  const labels = {
    guide: 'Continua',
    menu: 'Apri il menu',
    engine: `Continua con ${engineMode === 'ironsworn' ? 'Ironsworn' : 'BECMI'}`,
    character: hasCharacter ? 'Continua' : 'Nuovo personaggio',
    adventure: 'Nuova avventura',
  };
  const instructionNode = document.getElementById('firstGameInstruction');
  if (instructionNode.textContent !== text) instructionNode.textContent = text;
  firstGameNext.textContent = labels[firstGameStep];
  firstGameTarget = document.getElementById(id);
  firstGameTarget.classList.add('first-game-target');
}

function showFirstGameStep(step) {
  firstGameStep = step;
  renderFirstGame();
  if (!firstGameTarget?.closest('#sidebar')) return;
  if (mobileSidebar.matches) setSidebarOpen(true);
  firstGameTarget.scrollIntoView({block:'nearest'});
}

function dismissFirstGame() {
  firstGameDismissed = true;
  if (firstGame.contains(document.activeElement)) document.getElementById('rulesBtn').focus();
  renderFirstGame();
}

firstGameNext.onclick = () => {
  if (firstGame.hidden) return;
  if (firstGameStep === 'guide') {
    showFirstGameStep(mobileSidebar.matches && !document.body.classList.contains('sidebar-open') ? 'menu' : 'engine');
  } else if (firstGameStep === 'menu') {
    showFirstGameStep('engine');
  } else if (firstGameStep === 'engine') {
    showFirstGameStep('character');
  } else if (firstGameStep === 'character' && charactersForEngine(engineMode).length) {
    showFirstGameStep('adventure');
  } else {
    document.getElementById(firstGameStep === 'character' ? 'newCharBtn' : 'newBtn').click();
  }
};
document.getElementById('firstGameLater').onclick = dismissFirstGame;
firstGameSkip.onchange = async () => {
  if (!firstGameSkip.checked) return;
  const error = document.getElementById('firstGameError');
  const userId = state.user.id;
  firstGameSkip.disabled = true;
  error.hidden = true;
  try {
    await api('/api/tutorial/skip', {});
    if (state?.user.id === userId) dismissFirstGame();
  } catch (e) {
    if (state?.user.id !== userId) return;
    firstGameSkip.checked = false;
    error.textContent = e.message;
    error.hidden = false;
  } finally {
    firstGameSkip.disabled = false;
  }
};
mobileSidebar.addEventListener('change', () => showFirstGameStep(firstGameStep));

let activeInventoryName = null;
let activeDrawerCommand = null;
let drawerRequestId = 0;
let inventoryReturnFocus = null;

function openDrawer(title, content, inventoryName = null, drawerCommand = null) {
  closeSidebar();
  inventoryReturnFocus = document.activeElement;
  activeInventoryName = inventoryName;
  activeDrawerCommand = drawerCommand;
  drawerRequestId += 1;
  document.getElementById('inventoryTitle').textContent = title;
  document.getElementById('inventoryContent').replaceChildren(
    content instanceof Node ? content : document.createTextNode(content)
  );
  document.body.classList.add('inventory-open');
  document.getElementById('inventoryPanel').setAttribute('aria-hidden', 'false');
  document.getElementById('inventoryClose').focus();
}

function openCommandsDrawer() {
  openDrawer('Comandi disponibili', '');
  const content = document.getElementById('inventoryContent');
  content.replaceChildren();
  const adventure = state?.adventures.find(item => item.id === activeId);
  const isIronsworn = (adventure?.motore || engineMode) === 'ironsworn';
  const actor = document.getElementById('actionActor').value;
  const character = state?.characters.find(character => character.nome === actor);
  const isCleric = character?.classe?.toLowerCase() === 'chierico';
  const spellCommand = isCleric ? '/incantesimi' : '/magia';
  const list = document.createElement('ul');
  list.className = 'command-help-list';
  const commands = isIronsworn ? IRONSWORN_COMMANDS : BECMI_COMMANDS;
  commands.forEach(command => {
    if (command.spellCommand && command.value !== spellCommand) return;
    const item = document.createElement('li');
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'command-shortcut';
    button.textContent = command.label;
    button.title = command.value === '/mosse' ? 'Apri le mosse' : 'Inserisci ' + command.label;
    button.onclick = () => {
      if (command.value === '/mosse') return sendAction({action: command.value, actor});
      const input = document.getElementById('action');
      input.value = command.value;
      input.focus();
      input.setSelectionRange(input.value.length, input.value.length);
      closeInventory();
    };
    const description = document.createElement('span');
    description.textContent = command.description;
    item.append(button, description);
    list.appendChild(item);
  });
  content.appendChild(list);
}

function closeInventory() {
  const panel = document.getElementById('inventoryPanel');
  const focusIsInside = panel.contains(document.activeElement);
  document.body.classList.remove('inventory-open');
  activeInventoryName = null;
  activeDrawerCommand = null;
  drawerRequestId += 1;
  if (focusIsInside) {
    const focusTarget = inventoryReturnFocus?.isConnected
      ? inventoryReturnFocus
      : document.getElementById('commandsBtn');
    focusTarget?.focus();
  }
  inventoryReturnFocus = null;
  panel.setAttribute('aria-hidden', 'true');
}

document.getElementById('sidebarToggle').onclick = () => {
  const open = !document.body.classList.contains('sidebar-open');
  setSidebarOpen(open);
  if (open && !firstGame.hidden && firstGameStep === 'menu') showFirstGameStep('engine');
};
document.getElementById('sidebarBackdrop').onclick = closeSidebar;
document.getElementById('inventoryBackdrop').onclick = closeInventory;
document.getElementById('inventoryClose').onclick = closeInventory;
document.getElementById('diaryBtn').onclick = openDiary;
document.getElementById('diaryClose').onclick = () => document.getElementById('diaryDialog').close();
document.getElementById('diaryDialog').addEventListener('close', () => { activeDiaryAdventureId = null; });
document.getElementById('diarySave').onclick = saveDiaryNote;
document.addEventListener('keydown', event => {
  if (event.key === 'Escape') {
    closeSidebar();
    closeInventory();
  }
});

document.getElementById('commandsBtn').onclick = openCommandsDrawer;

async function api(url, data, trackDatabaseActivity = Boolean(data), signal) {
  const generation = sessionGeneration;
  if (trackDatabaseActivity) setDatabaseActivity(true);
  try {
    const res = await fetch(url, data
      ? {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),signal}
      : {signal});
    handleUnauthorized(res, generation);
    let json;
    try { json = await res.json(); }
    catch (error) {
      if (signal?.aborted || error.name === 'AbortError') throw error;
      throw new Error('Il server non ha restituito una risposta valida. Riprova tra poco.');
    }
    if (!json || typeof json !== 'object') {
      throw new Error('Il server non ha restituito una risposta valida. Riprova tra poco.');
    }
    if (!res.ok) {
      const error = new Error(json.error || 'Richiesta non riuscita.');
      error.status = res.status;
      throw error;
    }
    return json;
  } catch (error) {
    if (error instanceof TypeError && !signal?.aborted) {
      throw new Error('Connessione al server non disponibile. Riprova tra poco.');
    }
    throw error;
  } finally {
    if (trackDatabaseActivity) setDatabaseActivity(false);
  }
}

let authenticated = false;
let sessionGeneration = 0;
let presenceInFlight = false;
let sessionChecked = false;
let sessionCheckInFlight = false;
const pendingLogoutKey = 'dnd_web_pending_logout';
let pendingLogout = false;
let logoutRequest = null;
try { pendingLogout = localStorage.getItem(pendingLogoutKey) === '1'; }
catch {}

function handleUnauthorized(response, generation) {
  if (response.status === 401 && authenticated && generation === sessionGeneration) {
    showLogin('La sessione è scaduta. Accedi di nuovo.');
  }
}

function completeLogout() {
  if (!pendingLogout) return Promise.resolve();
  logoutRequest ??= api('/api/logout', {}).then(() => {
    pendingLogout = false;
    try { localStorage.removeItem(pendingLogoutKey); }
    catch {}
  }).finally(() => { logoutRequest = null; });
  return logoutRequest;
}

async function updatePresence() {
  if (!authenticated || presenceInFlight) return;
  presenceInFlight = true;
  try { return await api('/api/presence', {}, false); }
  finally { presenceInFlight = false; }
}

let stateRefresh = null;
let stateNeedsRefresh = false;
let renderedAdventureId = null;
let renderedStorySnapshot = '';
let renderedStoryMarkup = '';
let renderedStoryPageCount = 0;
let storyPageIndex = 0;
const STORY_PAGE_LINE_LIMIT = 60;

async function loadLoginSponsorship() {
  const box = document.getElementById('loginSponsorship');
  box.hidden = true;
  try {
    const settings = await api('/api/sponsorship');
    if (!settings.enabled || authenticated) return;
    document.getElementById('sponsorshipLink').href = settings.url;
    showSponsorshipQr(document.getElementById('sponsorshipQr'), settings.qr);
    box.hidden = false;
  } catch {
    // The donation panel is optional and must not interrupt login.
  }
}

function showSponsorshipQr(image, qr) {
  image.hidden = !qr;
  if (qr) image.src = qr;
  else image.removeAttribute('src');
}

function showLogin(message = '') {
  authenticated = false;
  sessionGeneration += 1;
  stateRefresh?.abort();
  document.querySelectorAll('dialog[open]').forEach(dialog => dialog.close('cancel'));
  closeInventory();
  document.getElementById('gameView').hidden = true;
  document.getElementById('adminView').hidden = true;
  document.getElementById('cemeteryView').hidden = true;
  document.getElementById('rulesView').hidden = true;
  document.getElementById('loginView').hidden = false;
  document.getElementById('sessionLoading').hidden = true;
  document.getElementById('loginForm').hidden = false;
  document.getElementById('loginPassword').value = '';
  void loadLoginSponsorship();
  document.getElementById('loginMessage').textContent = message;
  activeId = null;
  selectedActors.clear();
  actionDrafts.clear();
  composerAdventureId = null;
  document.getElementById('action').value = '';
  autoSelectAdventure = true;
  state = null;
  firstGameStep = 'guide';
  firstGameDismissed = false;
  firstGameSkip.checked = false;
  document.getElementById('firstGameError').hidden = true;
  closeSidebar();
  renderFirstGame();
  stateNeedsRefresh = false;
  document.getElementById('newCharBtn').disabled = true;
  document.getElementById('newBtn').disabled = true;
  renderedAdventureId = null;
  renderedStorySnapshot = '';
  renderedStoryMarkup = '';
  renderedStoryPageCount = 0;
  storyPageIndex = 0;
}

async function showGame(user) {
  authenticated = true;
  sessionGeneration += 1;
  document.getElementById('loginView').hidden = true;
  document.getElementById('adminView').hidden = true;
  document.getElementById('cemeteryView').hidden = true;
  document.getElementById('rulesView').hidden = true;
  document.getElementById('gameView').hidden = false;
  document.getElementById('currentUser').textContent = user.username;
  document.getElementById('adminBtn').hidden = !user.is_admin;
  try { await updatePresence(); }
  catch (error) { reportPollingError(error); }
  if (authenticated) {
    try { await refresh(); }
    catch (error) { reportPollingError(error); }
  }
}

document.getElementById('loginForm').onsubmit = async event => {
  event.preventDefault();
  const message = document.getElementById('loginMessage');
  try {
    await completeLogout();
    const result = await api('/api/login', {
      username:document.getElementById('loginUsername').value,
      password:document.getElementById('loginPassword').value
    });
    document.getElementById('loginPassword').value = '';
    await showGame(result.user);
  } catch(e) { message.textContent = e.message; }
};

document.getElementById('logoutBtn').onclick = async () => {
  pendingLogout = true;
  try { localStorage.setItem(pendingLogoutKey, '1'); }
  catch {}
  showLogin();
  try {
    await completeLogout();
  } catch(e) { document.getElementById('loginMessage').textContent = e.message; }
};

document.getElementById('adminBtn').onclick = openAdmin;
document.getElementById('adminLogoutBtn').onclick = () => document.getElementById('logoutBtn').click();
document.getElementById('rulesBtn').onclick = openRules;
document.getElementById('rulesLogoutBtn').onclick = () => document.getElementById('logoutBtn').click();
document.getElementById('creditsBtn').onclick = () => document.getElementById('creditsDialog').showModal();
document.getElementById('creditsClose').onclick = () => document.getElementById('creditsDialog').close();
document.getElementById('rulesBack').onclick = async () => {
  document.getElementById('rulesView').hidden = true;
  document.getElementById('gameView').hidden = false;
  document.getElementById('rulesBtn').focus();
  await refresh();
  if (!firstGame.hidden && firstGameStep === 'guide') firstGameNext.click();
};
document.getElementById('cemeteryBtn').onclick = () => {
  closeSidebar();
  closeInventory();
  document.getElementById('gameView').hidden = true;
  document.getElementById('cemeteryView').hidden = false;
  renderCemetery();
};
document.getElementById('cemeteryBack').onclick = async () => {
  document.getElementById('cemeteryView').hidden = true;
  document.getElementById('gameView').hidden = false;
  await refresh();
};
document.getElementById('cemeteryLogoutBtn').onclick = () => document.getElementById('logoutBtn').click();
document.getElementById('adminBack').onclick = async () => {
  document.getElementById('adminView').hidden = true;
  document.getElementById('gameView').hidden = false;
  await refresh();
};

async function openAdmin() {
  document.getElementById('gameView').hidden = true;
  document.getElementById('adminView').hidden = false;
  document.getElementById('adminCurrentUser').textContent = document.getElementById('currentUser').textContent;
  await loadAdmin();
}

function openRules() {
  closeSidebar();
  closeInventory();
  document.getElementById('gameView').hidden = true;
  document.getElementById('adminView').hidden = true;
  document.getElementById('cemeteryView').hidden = true;
  document.getElementById('rulesView').hidden = false;
  document.getElementById('rulesTitle').focus();
}

async function loadAdmin() {
  const list = document.getElementById('adminUsers');
  const adventures = document.getElementById('adminAdventures');
  list.textContent = 'Caricamento account...';
  adventures.textContent = 'Caricamento avventure...';
  document.getElementById('adminApiKeyStatus').textContent = 'Caricamento stato chiave API...';
  setDatabaseActivity(true);
  try {
    const result = await api('/api/admin');
    fillSponsorshipSettings(result.sponsorship);
    list.replaceChildren();
    let rows = document.createDocumentFragment();
    for (const [index, username] of result.users.entries()) {
      const row = document.createElement('div');
      row.className = 'admin-user-row';
      const name = document.createElement('strong');
      name.textContent = username;
      const password = document.createElement('input');
      password.type = 'password';
      password.minLength = 10;
      password.placeholder = 'Nuova password';
      password.autocomplete = 'new-password';
      const update = document.createElement('button');
      update.type = 'button';
      update.textContent = 'Aggiorna';
      update.onclick = async () => {
        try {
          await api('/api/admin/users', {operation:'update', username, password:password.value});
          password.value = '';
          document.getElementById('adminUserMessage').textContent = `Password aggiornata per ${username}.`;
          await loadAdmin();
        } catch(e) { document.getElementById('adminUserMessage').textContent = e.message; }
      };
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'danger';
      remove.textContent = 'Elimina';
      remove.onclick = async () => {
        if (!confirm(`Eliminare l'account ${username}?`)) return;
        try {
          await api('/api/admin/users', {operation:'delete', username});
          await loadAdmin();
        } catch(e) { document.getElementById('adminUserMessage').textContent = e.message; }
      };
      row.append(name, password, update, remove);
      rows.append(row);
      if ((index + 1) % 40 === 0) {
        list.append(rows);
        rows = document.createDocumentFragment();
        await new Promise(resolve => setTimeout(resolve, 0));
      }
    }
    list.append(rows);
    adventures.replaceChildren();
    if (!result.adventures.length) adventures.textContent = 'Nessuna avventura presente.';
    for (const adventure of result.adventures) {
      const row = document.createElement('div');
      row.className = 'admin-user-row';
      const details = document.createElement('div');
      const title = document.createElement('strong');
      title.textContent = adventure.titolo;
      const date = document.createElement('div');
      date.className = 'muted';
      date.textContent = adventure.ultimo_messaggio
        ? `Ultimo messaggio: ${adventure.ultimo_messaggio}` : 'Nessun messaggio registrato';
      details.append(title, date);
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'danger';
      remove.textContent = 'Elimina';
      remove.setAttribute('aria-label', `Elimina avventura ${adventure.titolo}`);
      remove.onclick = async () => {
        if (!confirm(`Eliminare definitivamente l'avventura "${adventure.titolo}" e la sua cronaca?`)) return;
        remove.disabled = true;
        try {
          await api('/api/admin/delete-adventure', {adventure_id:adventure.id});
          document.getElementById('cleanupAdventuresMessage').textContent = `Avventura "${adventure.titolo}" eliminata.`;
          await loadAdmin();
        } catch(e) {
          document.getElementById('cleanupAdventuresMessage').textContent = e.message;
          remove.disabled = false;
        }
      };
      row.append(details, remove);
      adventures.append(row);
    }
    renderProvider(result.api_key);
  } catch(e) {
    list.replaceChildren();
    adventures.textContent = `Impossibile caricare le avventure: ${e.message}`;
    document.getElementById('adminApiKeyMessage').textContent = e.message;
  } finally {
    setDatabaseActivity(false);
  }
}

const sponsorshipFields = document.getElementById('adminSponsorshipFields');
const sponsorshipFile = document.getElementById('adminSponsorshipQr');
const sponsorshipRemove = document.getElementById('adminSponsorshipRemove');

function fillSponsorshipSettings(settings) {
  document.getElementById('adminSponsorshipEnabled').checked = settings.enabled;
  document.getElementById('adminSponsorshipUrl').value = settings.url;
  sponsorshipFile.value = '';
  sponsorshipRemove.checked = false;
  document.getElementById('adminSponsorshipRemoveRow').hidden = !settings.qr;
  showSponsorshipQr(document.getElementById('adminSponsorshipPreview'), settings.qr);
  sponsorshipFields.disabled = false;
}

sponsorshipFile.onchange = () => {
  if (sponsorshipFile.files.length) sponsorshipRemove.checked = false;
};
sponsorshipRemove.onchange = () => {
  if (sponsorshipRemove.checked) sponsorshipFile.value = '';
};

document.getElementById('adminSponsorshipForm').onsubmit = async event => {
  event.preventDefault();
  const message = document.getElementById('adminSponsorshipMessage');
  sponsorshipFields.disabled = true;
  message.textContent = 'Salvataggio…';
  try {
    const settings = {
      enabled:document.getElementById('adminSponsorshipEnabled').checked,
      url:document.getElementById('adminSponsorshipUrl').value.trim(),
    };
    const file = sponsorshipFile.files[0];
    if (file) {
      if (file.size > 256 * 1024) throw new Error('Il QR code può occupare al massimo 256 KB.');
      settings.qr = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result);
        reader.onerror = () => reject(new Error('Impossibile leggere il QR code.'));
        reader.readAsDataURL(file);
      });
    } else if (sponsorshipRemove.checked) {
      settings.qr = '';
    }
    const result = await api('/api/admin/sponsorship', settings);
    fillSponsorshipSettings(result.sponsorship);
    message.textContent = 'Impostazioni donazioni salvate.';
  } catch (error) {
    message.textContent = error.message;
  } finally {
    sponsorshipFields.disabled = false;
  }
};

document.getElementById('adminUserForm').onsubmit = async event => {
  event.preventDefault();
  const message = document.getElementById('adminUserMessage');
  try {
    const result = await api('/api/admin/users', {
      operation:'create',
      username:document.getElementById('newUsername').value,
      password:document.getElementById('newUserPassword').value
    });
    document.getElementById('newUsername').value = '';
    document.getElementById('newUserPassword').value = '';
    message.textContent = 'Utente creato.';
    await loadAdmin();
  } catch(e) { message.textContent = e.message; }
};

const providerSelect = document.getElementById('adminProvider');
let providerSettings;
function showProvider() {
  const name = providerSelect.value;
  const key = providerSettings.providers[name];
  document.getElementById('adminApiKey').value = '';
  document.getElementById('adminModel').value = key.model;
  document.getElementById('adminKeyEnv').textContent = name.toUpperCase() + '_API_KEY';
  document.getElementById('adminApiKeyStatus').textContent = key.configured
    ? `Chiave configurata (${key.source}) ${key.masked}` : 'Nessuna chiave configurata.';
  document.getElementById('adminApiKeyMessage').textContent = '';
}
function renderProvider(settings, selected = settings.active) {
  providerSettings = settings;
  providerSelect.value = settings.active;
  document.getElementById('adminActiveProvider').textContent =
    `Attivo · ${providerSelect.selectedOptions[0].textContent} · ${settings.model}`;
  providerSelect.value = selected;
  showProvider();
}
providerSelect.onchange = showProvider;
async function saveProvider(remove) {
  const name = providerSelect.value;
  if (remove && !confirm('Rimuovere la chiave salvata per ' + providerSelect.selectedOptions[0].textContent + '?')) return;
  const message = document.getElementById('adminApiKeyMessage');
  try {
    const result = await api('/api/admin/api-key', {
      provider:name, remove, model:remove ? providerSettings.providers[name].model : document.getElementById('adminModel').value.trim(),
      api_key:remove ? '' : document.getElementById('adminApiKey').value.trim()
    });
    renderProvider(result.api_key, name);
    message.textContent = remove ? 'Chiave locale rimossa.' : 'Configurazione attivata.';
  } catch(e) { message.textContent = e.message; }
}
document.getElementById('saveApiKey').onclick = () => saveProvider(false);
document.getElementById('clearApiKey').onclick = () => saveProvider(true);

document.getElementById('cleanupAdventuresBtn').onclick = async () => {
  if (!confirm('Eliminare tutte le avventure, incluse quelle iniziali e senza proprietario? Questa operazione non si può annullare.')) return;
  const button = document.getElementById('cleanupAdventuresBtn');
  const message = document.getElementById('cleanupAdventuresMessage');
  button.disabled = true;
  try {
    const result = await api('/api/admin/cleanup-adventures', {});
    message.textContent = `Eliminate ${result.deleted} avventure.`;
    await loadAdmin();
  } catch(e) { message.textContent = e.message; }
  finally { button.disabled = false; }
};

function escapeHtml(value) {
  const div = document.createElement('div');
  div.textContent = value;
  return div.innerHTML.replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

function renderCemetery() {
    const cemeteryList = document.getElementById('cemeteryList');
    const cemetery = engineMode === 'ironsworn'
        ? (state?.ironsworn_cemetery || [])
        : (state?.cemetery || []);

    if (!cemetery.length) {
        cemeteryList.className = 'cemetery-empty';
        cemeteryList.textContent = 'Il cimitero è vuoto.';
        return;
    }

    cemeteryList.className = 'cemetery-grid';

    const owned = new Set(
        (state.owned_characters || []).map(character =>
            character.nome.toLocaleLowerCase()
        )
    );

    const cards = cemetery.map(character => {
        if (engineMode === 'ironsworn') {
            return `
                <article class="cemetery-card">
                    <h3>${escapeHtml(character.nome)}</h3>
                    <div>${escapeHtml(character.origine || 'Ironsworn')}</div>
                    <div class="muted">Personaggio Ironsworn deceduto</div>
                    <button
                        class="character-delete danger"
                        type="button"
                        data-character="${escapeHtml(character.nome)}"
                        aria-label="Elimina ${escapeHtml(character.nome)}"
                        title="Elimina personaggio"
                        style="margin-top:10px"
                    >Elimina personaggio</button>
                </article>
            `;
        }

        return `
            <article class="cemetery-card">
                <h3>${escapeHtml(character.nome)}</h3>
                <div>${escapeHtml(character.classe)}${character.razza ? ` | ${escapeHtml(character.razza)}` : ''}</div>
                <div>Livello ${character.livello} | PF ${character.pf_attuali}/${character.pf_max}</div>
                <div>Caduto nell'avventura: ${escapeHtml(character.avventura_morte || 'Avventura non registrata')}</div>
                <div class="muted">Personaggio non più giocabile</div>
                ${owned.has(character.nome.toLocaleLowerCase()) ? `
                    <button
                        class="character-delete danger"
                        type="button"
                        data-character="${escapeHtml(character.nome)}"
                        style="margin-top:10px"
                    >Elimina personaggio</button>
                ` : ''}
            </article>
        `;
    }).join('');

    cemeteryList.innerHTML = cards;

    cemeteryList.querySelectorAll('.character-delete').forEach(button => {
        button.onclick = () => {
            if (engineMode === 'ironsworn') {
                deleteIronswornCharacter(button.dataset.character);
            } else {
                deleteCharacter(button.dataset.character);
            }
        };
    });
}

async function deleteCharacter(name) {
  if (!confirm(`Eliminare definitivamente il personaggio "${name}"?`)) return;
  const cemeteryVisible = !document.getElementById('cemeteryView').hidden;
  try {
    await api('/api/character/delete', {character:name});
    await refresh(true);
    if (!cemeteryVisible) document.getElementById('output').textContent = `Personaggio ${name} eliminato.`;
  } catch(e) { alert(e.message); }
}

async function deleteIronswornCharacter(name) {
  if (!confirm(`Eliminare definitivamente il personaggio Ironsworn "${name}"?`)) return;
  try {
    await api('/api/ironsworn/character/delete', {character:name});
    await refresh(true);
  } catch(e) { alert(e.message); }
}

function ironswornAssetOptions(assets) {
  const groups = {};
  assets.forEach(asset => { (groups[asset.categoria] = groups[asset.categoria] || []).push(asset); });
  return Object.entries(groups).map(([category, items]) =>
    `<optgroup label="${escapeHtml(category)}">` + items.map(asset => {
      const label = asset.descrizione ? `${asset.nome} — ${asset.descrizione}` : asset.nome;
      return `<option value="${escapeHtml(asset.id)}">${escapeHtml(label)}</option>`;
    }).join('') + '</optgroup>'
  ).join('');
}

function ironswornAdvanceButton(name) {
  return `<button class="level-up-button" type="button" data-character="${name}" title="Spendi XP" aria-label="Spendi XP per ${name}">&#8593;</button>`;
}

function renderIronsworn() {
  const data = state.ironsworn;
  const list = document.getElementById('ironswornCharacterList');
  list.innerHTML = data.characters.length ? data.characters.map(c =>
    `<div class="hero"><div class="party-hero-head"><span><strong>${escapeHtml(c.nome)}</strong>${c.avanzamento_disponibile ? ironswornAdvanceButton(escapeHtml(c.nome)) : ''}</span><button class="ironsworn-delete danger" type="button" data-character="${escapeHtml(c.nome)}" aria-label="Elimina ${escapeHtml(c.nome)}" title="Elimina personaggio">×</button></div>` +
    `<div class="muted">${escapeHtml(c.origine)} · ${escapeHtml(c.asset.join(', '))}</div></div>`
  ).join('') : '<div class="muted">Nessun personaggio Ironsworn.</div>';
  list.querySelectorAll('.ironsworn-delete').forEach(button => {
    button.onclick = () => deleteIronswornCharacter(button.dataset.character);
  });
  bindIronswornAdvancement(list);
  const options = data.options;
  const origin = document.getElementById('ironswornCharOrigin');
  if (!origin.options.length) {
    origin.innerHTML = options.origini.map(o => `<option value="${escapeHtml(o.key)}">${escapeHtml(o.nome)}</option>`).join('');
  }
  const stats = document.getElementById('ironswornStats');
  if (!stats.children.length) {
    stats.innerHTML = options.statistiche.map(s =>
      `<label for="ironsworn-stat-${escapeHtml(s.key)}">${ironswornStatIcon(s.key)}${escapeHtml(s.nome)}</label>` +
      `<select id="ironsworn-stat-${escapeHtml(s.key)}" data-stat="${escapeHtml(s.key)}">` +
      [...new Set(options.valori)].sort((a, b) => b - a).map(v => `<option value="${v}">${v}</option>`).join('') + '</select>'
    ).join('');
    [...stats.querySelectorAll('select')].forEach((select, i) => { select.value = options.valori[i]; });
  }
  const assets = document.getElementById('ironswornAssets');
  if (!assets.children.length) {
    const html = ironswornAssetOptions(options.asset);
    const descriptions = new Map(options.asset.map(asset => [asset.id, asset.descrizione]));
    assets.innerHTML = Array.from({length: options.num_asset}, (_, index) =>
      `<select class="ironsworn-asset" aria-label="Vantaggio iniziale ${index + 1}">${html}</select>` +
      '<p class="muted ironsworn-asset-description"></p>'
    ).join('');
    [...assets.querySelectorAll('select')].forEach((select, index) => {
      select.selectedIndex = index;
      const description = select.nextElementSibling;
      const updateDescription = () => {
        description.textContent = descriptions.get(select.value) || '';
        description.hidden = !description.textContent;
      };
      select.addEventListener('change', updateDescription);
      updateDescription();
    });
  }
}

function updateCharEngineFields() {
  const ironsworn = engineMode === 'ironsworn';
  document.getElementById('charEngineLabel').textContent = ironsworn ? 'Ironsworn' : 'BECMI';
  document.getElementById('dndCharFields').hidden = ironsworn;
  document.getElementById('charLevel').disabled = ironsworn;
  document.getElementById('ironswornCharFields').hidden = !ironsworn;
}

const DICE_SIMULATOR_URL = 'https://dice-simulator.com/app/';
const DICE_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="m12 2 9 5v10l-9 5-9-5V7l9-5Z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="m3.5 7.3 8.5 5 8.5-5M12 12.3V22" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linejoin="round"/><circle cx="8" cy="8" r="1" fill="currentColor"/><circle cx="16" cy="8" r="1" fill="currentColor"/><circle cx="12" cy="17" r="1" fill="currentColor"/></svg>';

function requestsDiceRoll(text) {
  return /\b(?:tira(?:te)?|lancia(?:te)?|effettua(?:te)?|esegui(?:te)?|fai|fate)\b.{0,100}\b(?:dado|dadi|tiro|tiri)\b|\b(?:tira(?:te)?|lancia(?:te)?|effettua(?:te)?|esegui(?:te)?|fai|fate)\b.{0,100}(?:\d*d\d+)\b|\b(?:dado|dadi)\b.{0,60}\b(?:tira|lancia|effettua|esegui|fai|fate)\b/i.test(text);
}

function openDicePopup(event) {
  const link = event.currentTarget;
  if (!link.hasAttribute('href')) return;
  const width = Math.min(1000, window.screen.availWidth);
  const height = Math.min(350, window.screen.availHeight);
  const popup = window.open(link.href, 'dndDicePopup', `popup=yes,width=${width},height=${height},resizable=yes,scrollbars=yes`);
  if (popup) {
    event.preventDefault();
    popup.focus();
  }
}

const partyDiceToggle = document.getElementById('partyDiceToggle');
partyDiceToggle.innerHTML = DICE_ICON + '<span aria-hidden="true">—</span>';
let changingPartyDice = false;
partyDiceToggle.onclick = async () => {
  const adventure = activeOnlineAdventure();
  if (!adventure || partyDiceToggle.disabled) return;
  const mode = adventure.modalita === 'interattiva' ? 'classica' : 'interattiva';
  changingPartyDice = true;
  renderPartyDice(adventure);
  try {
    const result = await api('/api/action', {
      adventure_id:adventure.id, action:`/modalita ${mode}`, actor:actionActor.value
    });
    const cachedAdventure = state?.adventures.find(item => item.id === adventure.id);
    if (cachedAdventure && result.adventure?.id === adventure.id) {
      stateRefresh?.abort();
      cachedAdventure.modalita = result.adventure.modalita;
    }
  } catch (error) {
    document.getElementById('output').textContent = error.message;
  } finally {
    changingPartyDice = false;
    renderPartyDice(activeOnlineAdventure());
  }
};

const manualDiceDialog = document.getElementById('manualDiceDialog');
const manualDiceSimulator = document.getElementById('manualDiceSimulator');
manualDiceSimulator.href = DICE_SIMULATOR_URL;
manualDiceSimulator.addEventListener('click', openDicePopup);
document.getElementById('manualDiceCancel').onclick = () => manualDiceDialog.close();

function requestManualDice(roll) {
  const fields = document.getElementById('manualDiceFields');
  const rollButton = document.getElementById('manualDiceRoll');
  document.getElementById('manualDiceActor').textContent = roll.actor;
  const actionRoll = roll.faces.length === 3 && roll.faces[0] === 6;
  fields.innerHTML = roll.faces.map((faces, index) => {
    const position = roll.positions?.[index];
    const label = position !== undefined ? ironswornActionDice[position]
      : actionRoll && index === 0 ? 'Dado azione (d6)'
        : faces === 10 && roll.faces.length > 1 ? `Dado sfida ${index + 1 - Number(actionRoll)} (d10)` : `Dado d${faces}`;
    return `<label>${label}<input type="number" inputmode="numeric" min="1" max="${faces}" step="1" required></label>`;
  }).join('');
  const counts = new Map();
  for (const faces of roll.faces) counts.set(faces, (counts.get(faces) || 0) + 1);
  rollButton.textContent = 'Lancia ' + [...counts].map(([faces, count]) => `${count}d${faces}`).join(' + ');
  rollButton.disabled = false;
  rollButton.onclick = () => {
    fields.querySelectorAll('input').forEach((input, index) => {
      input.valueAsNumber = Math.floor(Math.random() * roll.faces[index]) + 1;
    });
    rollButton.disabled = true;
  };
  manualDiceDialog.returnValue = '';
  return new Promise(resolve => {
    manualDiceDialog.addEventListener('close', () => resolve(manualDiceDialog.returnValue === 'confirm'
      ? [...fields.querySelectorAll('input')].map(input => input.valueAsNumber) : null), {once:true});
    manualDiceDialog.showModal();
  });
}

function renderPartyDice(adventure) {
  const playerRolls = adventure?.modalita === 'interattiva';
  const automatic = adventure?.motore === 'ironsworn';
  partyDiceToggle.disabled = !adventure || changingPartyDice || actionActor.disabled;
  partyDiceToggle.setAttribute('aria-pressed', String(playerRolls));
  partyDiceToggle.title = !adventure ? 'Dadi: nessuna avventura selezionata'
    : playerRolls ? 'Tiri manuali attivi. Passa ai tiri automatici.'
    : 'Tiri manuali disattivi. Passa ai tiri del giocatore.';
  partyDiceToggle.lastElementChild.textContent = !adventure ? '—' : playerRolls ? 'PG' : automatic ? 'Auto' : 'DM';
}

function estimateStoryLines(text, container) {
  const canvas = estimateStoryLines.canvas || (estimateStoryLines.canvas = document.createElement('canvas'));
  const context = canvas.getContext('2d');
  if (!context) return Math.max(1, String(text).split(/\r?\n/).length);
  context.font = getComputedStyle(container).font;
  const messageWidth = Math.max(1, Math.min(900, container.clientWidth - 48) - 38);
  let lines = 0;
  for (const paragraph of String(text).split(/\r?\n/)) {
    if (!paragraph) { lines++; continue; }
    let line = '';
    for (const word of paragraph.split(/\s+/)) {
      const candidate = line ? `${line} ${word}` : word;
      if (line && context.measureText(candidate).width > messageWidth) {
        lines++;
        line = word;
      } else {
        line = candidate;
      }
    }
    lines++;
  }
  return Math.max(1, lines);
}

function wrapStoryText(text, container) {
  const canvas = estimateStoryLines.canvas || (estimateStoryLines.canvas = document.createElement('canvas'));
  const context = canvas.getContext('2d');
  if (!context) return String(text);
  context.font = getComputedStyle(container).font;
  const messageWidth = Math.max(1, Math.min(900, container.clientWidth - 48) - 38);
  const wrappedParagraphs = String(text).split(/\r?\n/).map(paragraph => {
    if (!paragraph) return '';
    const lines = [];
    let line = '';
    for (const word of paragraph.split(/\s+/)) {
      const candidate = line ? `${line} ${word}` : word;
      if (line && context.measureText(candidate).width > messageWidth) {
        lines.push(line);
        line = word;
      } else {
        line = candidate;
      }
      while (line.length > 1 && context.measureText(line).width > messageWidth) {
        let splitAt = line.length - 1;
        while (splitAt > 1 && context.measureText(line.slice(0, splitAt)).width > messageWidth) splitAt--;
        lines.push(line.slice(0, splitAt));
        line = line.slice(splitAt);
      }
    }
    if (line) lines.push(line);
    return lines.join('\n');
  });
  return wrappedParagraphs.join('\n');
}

function paginateStory(story, container) {
  const pages = [];
  let page = [];
  let pageLines = 0;
  for (const message of story) {
    const messageLines = estimateStoryLines(message.text, container);
    const diceRequested = message.role === 'model' && requestsDiceRoll(message.text);
    const fragments = messageLines > STORY_PAGE_LINE_LIMIT
      ? wrapStoryText(message.text, container).split('\n').reduce((chunks, line) => {
          if (!chunks.length || chunks[chunks.length - 1].length >= STORY_PAGE_LINE_LIMIT) chunks.push([]);
          chunks[chunks.length - 1].push(line);
          return chunks;
        }, []).map((lines, index, chunks) => ({
          ...message,
          text:lines.join('\n'),
          diceRequested,
          isFinalFragment:index === chunks.length - 1,
        }))
      : [{...message, diceRequested, isFinalFragment:true}];
    for (const fragment of fragments) {
      const fragmentLines = estimateStoryLines(fragment.text, container);
      if (page.length && pageLines + fragmentLines > STORY_PAGE_LINE_LIMIT) {
        pages.push(page);
        page = [];
        pageLines = 0;
      }
      page.push(fragment);
      pageLines += fragmentLines;
    }
  }
  if (page.length) pages.push(page);
  return pages.length ? pages : [[]];
}

function charactersForEngine(engine) {
  return engine === 'ironsworn' ? (state.ironsworn?.characters || []) : state.my_characters;
}

function characterOptionLabel(engine, c) {
  return engine === 'ironsworn'
    ? `${c.nome} - ${c.origine} | ${c.asset.join(', ')}`
    : `${c.nome} - Classe: ${c.classe} | Razza: ${c.razza || 'Umano'} Liv. ${c.livello}`;
}

function fillCharacterSelect(select, engine) {
  const selected = new Set([...select.selectedOptions].map(option => option.value));
  select.innerHTML = charactersForEngine(engine).map(c =>
    `<option value="${escapeHtml(c.nome)}">${escapeHtml(characterOptionLabel(engine, c))}</option>`
  ).join('');
  [...select.options].forEach(option => { option.selected = selected.has(option.value); });
  if (!select.multiple && !select.value && select.options.length) select.selectedIndex = 0;
}

function updatePartyOptions() {
  const engine = document.getElementById('advEngine').value;
  fillCharacterSelect(document.getElementById('advParty'), engine);
  document.getElementById('advDndOnly').hidden = engine === 'ironsworn';
}

function updateModuleOptions() {
  const moduleSelect = document.getElementById('advModule');
  const selectedModule = moduleSelect.value;
  const engineModules = (state.modules_by_engine || {})[document.getElementById('advEngine').value] || state.modules;
  const oracleOption = document.getElementById('advEngine').value === 'ironsworn'
    ? '<option value="__oracolo__">Inizio da oracolo (spunto casuale)</option>' : '';
  moduleSelect.innerHTML = '<option value="">Scenario predefinito</option>' + oracleOption +
    engineModules.map(m => `<option value="${escapeHtml(m)}">${escapeHtml(m)}</option>`).join('');
  if ([...moduleSelect.options].some(option => option.value === selectedModule)) moduleSelect.value = selectedModule;
}

async function refresh(force = false, conditional = false) {
  if (!authenticated || characterDialog.open || adventureDialog.open ||
      (!force && document.getElementById('gameView').hidden)) return;
  if (stateRefresh) {
    if (conditional) return;
    stateRefresh.abort();
  }
  const controller = new AbortController();
  stateRefresh = controller;
  try {
    const url = conditional && state?.revision
      ? `/api/state?revision=${encodeURIComponent(state.revision)}` : '/api/state';
    const nextState = await api(url, undefined, false, controller.signal);
    if (controller.signal.aborted) return;
    document.getElementById('refreshError').textContent = '';
    stateNeedsRefresh = false;
    if (nextState.unchanged) return;
    const previousState = state;
    state = nextState;
    if (state.revision !== previousState?.revision || !state.revision) {
      renderState(previousState);
    }
    document.getElementById('newCharBtn').disabled = false;
    document.getElementById('newBtn').disabled = false;
    renderFirstGame();
  } catch (e) {
    if (controller.signal.aborted) return;
    stateNeedsRefresh = true;
    document.getElementById('refreshError').textContent = `Errore nel caricamento dei dati: ${e.message}`;
    throw e;
  } finally {
    if (stateRefresh === controller) stateRefresh = null;
  }
}

const renderedCharacterMarkup = new WeakMap();

function sameSnapshot(first, second) {
  return JSON.stringify(first) === JSON.stringify(second);
}

function adventureListSnapshot(adventures) {
  return adventures.map(({id, titolo, party, joined, members, can_delete}) =>
    [id, titolo, party.length, joined, members, can_delete]);
}

function renderState(previous = null) {
  const modeAdventures = state.adventures.filter(a => a.motore === engineMode);
  const characterCount = charactersForEngine(engineMode).length;
  const status = document.getElementById('status');
  const statusText = `${characterCount} personaggi | ${modeAdventures.length} sessioni | ${state.key_set ? `IA · ${state.ai_provider}` : 'Chiave mancante'}`;
  if (status.textContent !== statusText) status.textContent = statusText;
  const previousAdventures = previous?.adventures.filter(a => a.motore === engineMode);
  if (!previous || !sameSnapshot(adventureListSnapshot(previousAdventures), adventureListSnapshot(modeAdventures)) ||
      characterCount !== (engineMode === 'ironsworn' ? previous.ironsworn.characters : previous.my_characters).length) {
    renderAdventureButtons(modeAdventures);
  }
  if (!previous || !sameSnapshot(previous.ironsworn, state.ironsworn)) renderIronsworn();
  const myCharactersChanged = !previous || !sameSnapshot(previous.my_characters, state.my_characters);
  const ironswornCharactersChanged = !previous || !sameSnapshot(previous.ironsworn.characters, state.ironsworn.characters);
  if (myCharactersChanged) renderMyCharacters();
  if (myCharactersChanged || ironswornCharactersChanged) {
    updatePartyOptions();
    fillCharacterSelect(document.getElementById('joinCharacter'), joiningEngine);
  }
  if (!previous || !sameSnapshot(previous.races, state.races) || !sameSnapshot(previous.classes, state.classes)) {
    renderClasses();
  }
  if (!previous || !sameSnapshot(previous.modules, state.modules) ||
      !sameSnapshot(previous.modules_by_engine, state.modules_by_engine)) updateModuleOptions();
  if (!previous || !sameSnapshot(previous.additional_rules, state.additional_rules)) renderRuleOptions();

  if (!modeAdventures.some(a => a.id === activeId && a.joined)) {
    activeId = autoSelectAdventure ? modeAdventures.find(a => a.joined)?.id || null : null;
  }
  renderAdventureList();
  applyEngineMode();
  const activeAdventure = modeAdventures.find(a => a.id === activeId);
  if (!previous || !sameSnapshot(previousAdventures.find(a => a.id === activeId), activeAdventure) ||
      renderedAdventureId !== activeId || !sameSnapshot(previous.characters, state.characters)) renderActive();
  if (!previous || !sameSnapshot(previous.cemetery, state.cemetery) ||
      !sameSnapshot(previous.ironsworn_cemetery, state.ironsworn_cemetery)) renderCemetery();
  syncCharacterDrawer();
}

function renderAdventureButtons(modeAdventures) {
  const list = document.getElementById('adventureList');
  list.innerHTML = '';
  if (!modeAdventures.length) {
    list.textContent = 'Nessuna avventura con creatore online.';
    list.className = 'muted';
  } else {
    list.className = '';
  }
  modeAdventures.forEach(a => {
    const wrap = document.createElement('div');
    wrap.className = 'adv-wrap';
    const b = document.createElement('button');
    b.dataset.id = a.id;
    b.className = 'adv' + (a.id === activeId ? ' active' : '');
    b.textContent = `${a.titolo} (${a.party.length} PG)`;
    b.title = a.joined ? `Partecipanti: ${a.members.join(', ') || 'nessuno'}` : 'Sessione attiva: seleziona per unirti';
    b.onclick = () => a.joined ? selectAdventure(a.id) : openJoinDialog(a);
    wrap.appendChild(b);
    if (!a.joined) {
      const join = document.createElement('button');
      join.className = 'adv-delete';
      join.textContent = '+';
      join.title = 'Unisciti alla sessione';
      join.disabled = !charactersForEngine(a.motore).length;
      join.onclick = () => openJoinDialog(a);
      wrap.appendChild(join);
    } else if (a.can_delete) {
      const del = document.createElement('button');
      del.className = 'adv-delete';
      del.textContent = '×';
      del.title = 'Elimina avventura';
      del.onclick = async () => {
        if (!confirm(`Eliminare "${a.titolo}"?`)) return;
        await api('/api/delete',{adventure_id:a.id});
        if (activeId === a.id) activeId = null;
        await refresh();
      };
      wrap.appendChild(del);
    }
    list.appendChild(wrap);
  });
}

function renderMyCharacters() {
  const chars = document.getElementById('characterList');
  renderCharacterMarkup(chars, state.my_characters.length ? state.my_characters.map(c =>
    `<div class="hero"><div class="party-hero-head"><button class="secondary character-sheet" type="button" data-character="${escapeHtml(c.nome)}">${escapeHtml(c.nome)}</button><button class="character-delete danger" type="button" data-character="${escapeHtml(c.nome)}" aria-label="Elimina ${escapeHtml(c.nome)}" title="Elimina personaggio">×</button></div><span class="muted">Classe: ${escapeHtml(c.classe)} | Razza: ${escapeHtml(c.razza || 'Umano')} | Liv. ${c.livello} | PF ${c.pf_attuali}/${c.pf_max}</span></div>`
  ).join('') : '<div class="muted">Crea un personaggio per partecipare.</div>');
  bindCharacterSheets(chars);
  chars.querySelectorAll('.character-delete').forEach(button => {
    button.onclick = () => deleteCharacter(button.dataset.character);
  });
}

function renderClasses() {
  const classSelect = document.getElementById('charClass');
  const previousClass = classSelect.value;
  const raceSelect = document.getElementById('charRace');
  const selectedRace = raceSelect.value || 'Umano';
  raceSelect.innerHTML = state.races.map(race =>
    `<option value="${escapeHtml(race)}">${escapeHtml(race)}</option>`
  ).join('');
  if (state.races.includes(selectedRace)) raceSelect.value = selectedRace;
  const updateClassOptions = () => {
    const selectedClass = classSelect.value || previousClass;
    const matchingClasses = state.classes.filter(c => c.razza === raceSelect.value);
    classSelect.innerHTML = matchingClasses.map(c =>
      `<option value="${c.key}">${escapeHtml(c.nome)} (max Liv. ${c.livello_max})</option>`
    ).join('');
    if (matchingClasses.some(c => c.key === selectedClass)) classSelect.value = selectedClass;
  };
  updateClassOptions();
  raceSelect.onchange = updateClassOptions;
}

function renderRuleOptions() {
  const additionalRulesOptions = document.getElementById('additionalRulesOptions');
  const selectedRules = new Set([...additionalRulesOptions.querySelectorAll('input:checked')].map(input => input.value));
  additionalRulesOptions.replaceChildren();
  state.additional_rules.forEach(rule => {
    const label = document.createElement('label');
    label.className = 'rules-option';
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.value = rule.id;
    checkbox.checked = selectedRules.has(rule.id);
    const text = document.createElement('span');
    const title = document.createElement('strong');
    title.textContent = rule.titolo;
    const description = document.createElement('span');
    description.textContent = rule.descrizione;
    const details = document.createElement('span');
    details.className = 'muted';
    details.textContent = `${rule.compatibilita} · ${rule.implementazione}`;
    text.append(title, description, details);
    label.append(checkbox, text);
    additionalRulesOptions.appendChild(label);
  });
}

function applyEngineMode() {
  document.querySelectorAll('input[name="engineMode"]').forEach(r => { r.checked = r.value === engineMode; });
  document.getElementById('characterList').hidden = engineMode !== 'dnd';
  document.getElementById('ironswornCharacterList').hidden = engineMode !== 'ironsworn';
  document.getElementById('cemeteryBtn').hidden = false;
}

function saveEngineMode() {
  try { localStorage.setItem('dnd_web_engine', engineMode); }
  catch (error) { console.warn('Impossibile salvare la modalità nel browser.', error); }
}

document.querySelectorAll('input[name="engineMode"]').forEach(radio => {
  radio.onchange = () => {
    engineMode = radio.value;
    saveEngineMode();
    activeId = null;
    autoSelectAdventure = false;
    document.getElementById('output').textContent = '';
    applyEngineMode();
    if (state) renderState();
    if (!firstGame.hidden && firstGameStep === 'engine') showFirstGameStep('character');
  };
});
applyEngineMode();

function selectAdventure(id) {
  activeId = id;
  autoSelectAdventure = true;
  renderActive();
  renderAdventureList();
  syncCharacterDrawer();
  closeSidebar();
}

let joiningAdventureId = null;
let joiningEngine = 'dnd';
function openJoinDialog(adventure) {
  if (!charactersForEngine(adventure.motore).length) {
    alert('Crea prima un personaggio del modello di questa sessione per unirti.');
    return;
  }
  joiningAdventureId = adventure.id;
  joiningEngine = adventure.motore;
  fillCharacterSelect(document.getElementById('joinCharacter'), joiningEngine);
  document.getElementById('joinAdventureTitle').textContent = adventure.titolo;
  document.getElementById('joinDialog').showModal();
}

document.getElementById('joinSubmit').onclick = async event => {
  event.preventDefault();
  const button = document.getElementById('joinSubmit');
  button.disabled = true;
  try {
    await api('/api/join', {
      adventure_id:joiningAdventureId,
      character:document.getElementById('joinCharacter').value
    });
    dismissFirstGame();
    document.getElementById('joinDialog').close();
    selectAdventure(joiningAdventureId);
    await refresh();
  } catch(e) {
    alert(e.message);
    try { await refresh(); } catch(refreshError) { reportPollingError(refreshError); }
  }
  finally { button.disabled = false; }
};

function renderAdventureList() {
  document.querySelectorAll('.adv').forEach(b => {
    b.classList.toggle('active', b.dataset.id === activeId);
  });
}

function magicButton(character) {
  const className = character.classe?.trim().toLocaleLowerCase('it-IT');
  const icons = {
    mago: ['Grimorio', '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v17H6.5A2.5 2.5 0 0 0 4 22z"/><path d="M4 5.5v16M8 7h8M8 11h8"/>'],
    elfo: ['Grimorio', '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v17H6.5A2.5 2.5 0 0 0 4 22z"/><path d="M4 5.5v16M8 7h8M8 11h8"/>'],
    chierico: ['Preghiere', '<path d="M12 2v20M7 6h10M8 6c0 3 1.5 5 4 5s4-2 4-5M8 6c0 3-1.5 5-4 5M16 6c0 3 1.5 5 4 5M12 13c-3 0-5 2-5 5h10c0-3-2-5-5-5z"/>'],
    druido: ['Incantesimi del druido', '<path d="M20.5 3.5C12 3 5.5 5.5 4 11c-1 3.5 1 6 4.5 6 5.5 0 9-6.5 12-13.5Z"/><path d="M3 21c3-5 7-8 13-11"/>'],
    paladino: ['Preghiere', '<path d="M12 2v20M7 6h10M8 6c0 3 1.5 5 4 5s4-2 4-5M8 6c0 3-1.5 5-4 5M16 6c0 3 1.5 5 4 5M12 13c-3 0-5 2-5 5h10c0-3-2-5-5-5z"/>']
  };
  const icon = icons[className];
  if (!icon) return '';
  const [label, path] = icon;
  const name = escapeHtml(character.nome);
  return `<button class="magic-button" type="button" title="${label} di ${name}" aria-label="Mostra ${label.toLowerCase()} di ${name}" data-magic-character="${name}"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${path}</svg></button>`;
}

const actionActor = document.getElementById('actionActor');
let renderedActorOptions = '';
actionActor.onchange = () => {
  if (activeId) selectedActors.set(activeId, actionActor.value);
};

function renderActionActor(adventure) {
  const ironsworn = adventure?.motore === 'ironsworn';
  const allowDeathSaves = adventure?.regole_aggiuntive?.includes('morte_5e');
  const sheets = (ironsworn ? adventure.schede_ironsworn : state?.characters) || [];
  const byName = new Map(sheets.map(sheet => [sheet.nome.toLocaleLowerCase(), sheet]));
  const actors = (adventure?.party || []).map(name => byName.get(name.toLocaleLowerCase())).filter(sheet =>
    sheet?.owned_by_current_user && !sheet.morto && !sheet.deceduto &&
    (ironsworn || sheet.pf_attuali > 0 || allowDeathSaves)
  );
  const options = actors.length ? '<option value="">Gruppo</option>' + actors.map(sheet => {
    const label = !ironsworn && sheet.pf_attuali <= 0 ? `${sheet.nome} (0 PF)` : sheet.nome;
    return `<option value="${escapeHtml(sheet.nome)}">${escapeHtml(label)}</option>`;
  }).join('') : '<option value="">Nessun personaggio</option>';
  if (renderedActorOptions !== options) {
    actionActor.innerHTML = options;
    renderedActorOptions = options;
  }
  actionActor.disabled = !actors.length;
  const saved = selectedActors.get(adventure?.id);
  const defaultActor = actors.find(sheet => ironsworn || sheet.pf_attuali > 0) || actors[0];
  const preferGroup = (adventure?.party.length ?? 0) > (adventure?.online_member_count ?? 0);
  const selected = saved === '' || actors.some(sheet => sheet.nome === saved)
    ? saved : (preferGroup ? '' : defaultActor?.nome || '');
  if (actionActor.value !== selected) actionActor.value = selected;
}

function renderActive(allowAutoScroll = true) {
  const adv = state?.adventures.find(a => a.id === activeId && a.joined);
  const nextComposerId = adv?.id ?? null;
  if (composerAdventureId !== nextComposerId) {
    const input = document.getElementById('action');
    if (composerAdventureId) actionDrafts.set(composerAdventureId, input.value);
    input.value = actionDrafts.get(nextComposerId) || '';
    composerAdventureId = nextComposerId;
    document.getElementById('output').textContent = '';
    if (['/memoria', '/riassunto', '/ritiroarciere', '/costopericolo', '/sceltacombattimento', '/sceltasoggiorno', '/sceltamossa',
      'becmi-scene', 'becmi-command'].includes(activeDrawerCommand)) closeInventory();
  }
  renderActionActor(adv);
  const resumptions = document.getElementById('dangerResumptions');
  resumptions.replaceChildren();
  const becmiChoices = adv?.becmi_choices;
  resumptions.hidden = !adv?.danger_pending && (!becmiChoices?.length || actionActor.disabled);
  if (becmiChoices?.length && !actionActor.disabled) {
    const resume = document.createElement('button');
    resume.type = 'button';
    resume.className = 'secondary';
    resume.textContent = 'Scegli come procedere';
    resume.onclick = () => showBecmiChoices('Come procedi?', becmiChoices, adv.id, 'becmi-scene');
    resumptions.append(resume);
  }
  for (const {actor, command} of adv?.danger_resumptions || []) {
    const label = {
      '/riprendi': 'Riprendi la narrazione',
      '/slancio': 'Riprendi la scelta dello Slancio',
      '/ritiroarciere': 'Riprendi la raffica di Arciere',
      '/costopericolo': 'Scegli il costo del tiro',
      '/sceltacombattimento': 'Riprendi la scelta di combattimento',
      '/sceltasoggiorno': 'Riprendi la scelta di Soggiorna',
      '/sceltamossa': 'Riprendi la scelta della mossa',
    }[command];
    appendIronswornAction(resumptions, label, command, actor, adv.id, `${label} per ${actor}`);
  }
  if (adv?.danger_pending && !resumptions.hasChildNodes()) {
    resumptions.textContent = adv.narration_pending
      ? 'Il gruppo è in attesa della ripresa della narrazione.'
      : 'Il gruppo è in attesa di una scelta per il tiro.';
  }
  const messages = document.getElementById('messages');
  const party = document.getElementById('party');
  const title = document.getElementById('partyAdventureTitle');
  document.getElementById('diaryBtn').disabled = !adv;
  const engineInfo = document.getElementById('engineInfo');
  engineInfo.hidden = !adv;
  if (adv) {
    engineInfo.textContent = `Modello: ${adv.motore_info.modello} · Fonte: ${adv.motore_info.fonte}`;
    engineInfo.title = engineInfo.textContent;
  }
  const isIronsworn = adv?.motore === 'ironsworn';
  renderPartyDice(adv);
  document.getElementById('editPartyBtn').hidden = !adv?.can_delete;
  document.getElementById('rewardsBtn').hidden = !adv?.can_delete || isIronsworn;
  if (!adv) {
    title.textContent = 'Nessuna avventura selezionata';
    const placeholder = '<div class="message">Seleziona una sessione a cui partecipi o unisciti a una sessione disponibile.</div>';
    if (messages.innerHTML !== placeholder) messages.innerHTML = placeholder;
    renderedAdventureId = null;
    renderedStorySnapshot = '';
    renderedStoryMarkup = '';
    renderedStoryPageCount = 0;
    storyPageIndex = 0;
    document.getElementById('storyPagination').hidden = true;
    renderCharacterMarkup(party, '');
    return;
  }
  title.textContent = `${adv.titolo} — ${adv.members.join(', ') || 'nessun partecipante'}`;
  const wasAtBottom = messages.scrollHeight - messages.scrollTop - messages.clientHeight < 60;
  const adventureChanged = renderedAdventureId !== adv.id;
  const storySnapshot = JSON.stringify(adv.storia);
  const storyChanged = storySnapshot !== renderedStorySnapshot;
  const wasOnLatestPage = storyPageIndex >= renderedStoryPageCount - 1;
  const pages = paginateStory(adv.storia, messages);
  if (adventureChanged || (storyChanged && wasOnLatestPage)) storyPageIndex = pages.length - 1;
  storyPageIndex = Math.min(storyPageIndex, pages.length - 1);
  renderedStoryPageCount = pages.length;
  const currentPage = pages[storyPageIndex];
  const messageHtml = currentPage.map(m => {
    const isModel = m.role === 'model';
    const showDiceLink = isModel && m.isFinalFragment !== false && (m.diceRequested ?? requestsDiceRoll(m.text));
    const diceLink = showDiceLink
      ? `<a class="message-dice-link" href="${DICE_SIMULATOR_URL}" target="_blank" rel="noopener noreferrer" title="Apri i dadi online in un popup" aria-label="Apri i dadi online in un popup">${DICE_ICON}</a>`
      : '';
    const suggestion = !adv.danger_pending && m.isFinalFragment !== false && m.suggestion;
    const statIcon = suggestion && ironswornStatIcon(suggestion.stat);
    const statName = statIcon && state.ironsworn.options.statistiche.find(stat => stat.key === suggestion.stat)?.nome;
    const label = suggestion && escapeHtml(statName ? `${suggestion.label} con ${statName}` : suggestion.label);
    const suggestionAction = suggestion?.requires_confirmation ? 'Rivedi la proposta' : 'Accetta la proposta';
    const decision = suggestion?.alternative;
    const disabled = actionActor.disabled ? ' disabled' : '';
    const suggestionHtml = decision ? `<div class="asia-decision">
      <strong>${escapeHtml(suggestion.track)} · ${suggestion.progress}/10</strong>
      <button type="button" class="accept-suggestion"${disabled}>${label}</button>
      <button type="button" class="secondary continue-suggestion"${disabled}>${escapeHtml(decision.label)}</button>
      <small>Puoi anche descrivere un’altra azione con ${escapeHtml(suggestion.actor)}.</small></div>` : suggestion ? `<div class="action-suggestion"><button type="button" class="secondary accept-suggestion" title="${suggestionAction}: ${label}" aria-label="${suggestionAction}: ${label}"${actionActor.disabled ? ' disabled' : ''}>${statIcon || '→'}</button><span>${label}<small>oppure digita come vuoi procedere</small></span></div>` : '';
    return `<div class="message ${isModel ? 'model' : 'user'}">${escapeHtml(m.text)}${showDiceLink ? ` ${diceLink}` : ''}${suggestionHtml}</div>`;
  }).join('');
  const pagination = document.getElementById('storyPagination');
  pagination.hidden = pages.length <= 1;
  document.getElementById('storyPageStatus').textContent = pages.length > 1
    ? `Pagina ${storyPageIndex + 1} di ${pages.length}` : '';
  document.getElementById('storyPrevious').disabled = storyPageIndex === 0;
  document.getElementById('storyNext').disabled = storyPageIndex >= pages.length - 1;
  if (adventureChanged || storyChanged || renderedStoryMarkup !== messageHtml) {
    messages.innerHTML = messageHtml;
    renderedAdventureId = adv.id;
    renderedStorySnapshot = storySnapshot;
    renderedStoryMarkup = messageHtml;
    renderedStoryPageCount = pages.length;
    const accept = messages.querySelector('.accept-suggestion');
    if (accept) accept.onclick = () => {
      const suggestion = adv.storia.at(-1).suggestion;
      if (suggestion.requires_confirmation) return confirmTrackSuggestion(suggestion, adv.id);
      return sendAction(suggestion);
    };
    const more = messages.querySelector('.continue-suggestion');
    if (more) more.onclick = () => sendAction(adv.storia.at(-1).suggestion.alternative);
    messages.querySelectorAll('.message-dice-link').forEach(link => link.addEventListener('click', openDicePopup));
    if (allowAutoScroll && (adventureChanged || storyChanged && wasOnLatestPage || wasAtBottom)) {
      requestAnimationFrame(() => { messages.scrollTop = messages.scrollHeight; });
    }
  }
  if (isIronsworn) {
    renderCharacterMarkup(party, adv.party.map(name => {
      const c = adv.schede_ironsworn.find(x => x.nome.toLocaleLowerCase() === name.toLocaleLowerCase());
      if (!c) return `<div class="hero"><strong>${escapeHtml(name)}</strong><br><span class="muted">Scheda Ironsworn non trovata.</span></div>`;
      const safeName = escapeHtml(c.nome);
      const actions = c.owned_by_current_user ? partyCharacterActions(safeName) : '';
      const levelButton = c.owned_by_current_user && c.avanzamento_disponibile
        ? ironswornAdvanceButton(safeName) : '';
      return `<div class="hero${c.owned_by_current_user ? '' : ' other-player'}"><div class="party-hero-head"><span><strong>${safeName}</strong>${levelButton}</span>${actions}</div><div style="white-space:pre-wrap">${escapeHtml(c.riepilogo.split('\n').slice(1).join('\n'))}</div></div>`;
    }).join(''));
    bindPartyCharacterActions(party);
    bindIronswornAdvancement(party);
    return;
  }
  renderCharacterMarkup(party, adv.party.map(name => {
    const c = state.characters.find(x => x.nome.toLocaleLowerCase() === name.toLocaleLowerCase());
    if (!c) return `<div class="hero"><strong>${escapeHtml(name)}</strong><br><span class="muted">Scheda personaggio non trovata nel database.</span></div>`;
    const safeName = escapeHtml(c.nome);
    const ownerClass = c.owned_by_current_user ? '' : ' other-player';
    const actions = c.owned_by_current_user ? partyCharacterActions(safeName, magicButton(c)) : '';
    const levelButton = c.owned_by_current_user && c.livello_disponibile && !adv.avanzamenti_becmi?.includes(c.nome)
      ? `<button class="level-up-button" type="button" data-character="${safeName}" title="Avanzamento di livello disponibile" aria-label="Avanza di livello ${safeName}">&#8593;</button>` : '';
    return `<div class="hero${ownerClass}"><div class="party-hero-head"><span><strong>${safeName}</strong>${levelButton}</span>${actions}</div>Classe: ${escapeHtml(c.classe)} | Razza: ${escapeHtml(c.razza || 'Umano')}<br>Liv. ${c.livello}<br>PF ${c.pf_attuali}/${c.pf_max} | CA ${c.ca}</div>`;
  }).join(''));
  party.querySelectorAll('.level-up-button').forEach(button => {
    button.onclick = () => advanceCharacterLevel(button);
  });
  bindPartyCharacterActions(party);
  party.querySelectorAll('.magic-button').forEach(button => {
    button.onclick = () => showMagic(button.dataset.magicCharacter);
  });
}

function bindPartyCharacterActions(party) {
  bindCharacterSheets(party);
  party.querySelectorAll('.inventory-button').forEach(button => {
    button.onclick = () => showInventory(button.dataset.character);
  });
}

function partyCharacterActions(safeName, extra = '') {
  return `<div class="hero-actions"><button class="inventory-button" type="button" title="Visualizza inventario" aria-label="Visualizza inventario di ${safeName}" data-character="${safeName}"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M8.5 6V5a3.5 3.5 0 0 1 7 0v1M7 7h10a3 3 0 0 1 3 3v9H4v-9a3 3 0 0 1 3-3Z" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><path d="M8 12h8v4H8zM7 10v8M17 10v8" fill="none" stroke="#fff" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg></button><button class="character-sheet sheet-icon" type="button" title="Visualizza scheda" aria-label="Visualizza scheda di ${safeName}" data-character="${safeName}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6m-6 4h6m-6 4h4"/></svg></button>${extra}</div>`;
}

let rewardsLoadSequence = 0;

document.getElementById('rewardsBtn').onclick = async () => {
  const adventure = state?.adventures.find(item => item.id === activeId && item.joined && item.can_delete);
  if (!adventure) return;
  const sequence = ++rewardsLoadSequence;
  const dialog = document.getElementById('rewardsDialog');
  const message = document.getElementById('rewardsMessage');
  const list = document.getElementById('rewardsList');
  document.getElementById('rewardsTitle').textContent = `Ricompense conquistate — ${adventure.titolo}`;
  list.replaceChildren();
  message.textContent = 'Caricamento ricompense...';
  closeSidebar();
  dialog.showModal();
  try {
    const result = await api('/api/adventure/rewards', {adventure_id:adventure.id}, false);
    if (sequence !== rewardsLoadSequence || !dialog.open) return;
    message.textContent = result.rewards.length ? '' : 'Nessuna ricompensa conquistata registrata per questa partita.';
    const types = {mostro:'Mostro', obiettivo:'Obiettivo', tesoro:'Tesoro', oggetto:'Oggetto'};
    result.rewards.forEach(reward => {
      const entry = document.createElement('section');
      entry.className = 'reward-entry';
      const heading = document.createElement('strong');
      const gs = reward.tipo === 'mostro' && reward.gs !== null ? ` — GS ${reward.gs}, quantità ${reward.quantita}` : '';
      heading.textContent = `${types[reward.tipo] || reward.tipo}: ${reward.descrizione}${gs}`;
      const quotes = document.createElement('ul');
      reward.quote.forEach(quote => {
        const item = document.createElement('li');
        const objects = quote.oggetti.length ? `; oggetti: ${quote.oggetti.join(', ')}` : '';
        item.textContent = `${quote.nome}: ${quote.pe} PE, ${quote.mo} MO${objects}`;
        quotes.appendChild(item);
      });
      if (!reward.quote.length) {
        const item = document.createElement('li');
        item.textContent = 'Nessuna quota disponibile.';
        quotes.appendChild(item);
      }
      entry.append(heading, quotes);
      list.appendChild(entry);
    });
  } catch(e) {
    if (sequence === rewardsLoadSequence && dialog.open) message.textContent = e.message;
  }
};
document.getElementById('rewardsClose').onclick = () => document.getElementById('rewardsDialog').close();
document.getElementById('rewardsDialog').addEventListener('close', () => { rewardsLoadSequence++; });

const EDIT_CHARACTER_FIELDS = [
  ['livello', 'Livello', 'number'], ['allineamento', 'Allineamento', 'alignment'],
  ['forza', 'Forza', 'number'], ['intelligenza', 'Intelligenza', 'number'],
  ['saggezza', 'Saggezza', 'number'], ['destrezza', 'Destrezza', 'number'],
  ['costituzione', 'Costituzione', 'number'], ['carisma', 'Carisma', 'number'],
  ['pf_attuali', 'PF attuali', 'number'], ['pf_max', 'PF massimi', 'number'],
  ['ca', 'Classe armatura', 'number'], ['mo', 'Monete oro', 'number'], ['pe', 'Esperienza', 'number'],
  ['deceduto', 'Stato', 'death'], ['equip', 'Inventario (una voce per riga)', 'list'],
  ['incantesimi_appresi', 'Incantesimi o preghiere appresi (uno per riga)', 'list'],
  ['incantesimi_memorizzati', 'Incantesimi preparati (uno per riga)', 'list'],
  ['slot_usati', 'Slot usati (JSON, es. {"1": 1})', 'json']
];
const EDIT_IRONSWORN_FIELDS = [
  ['edge', 'Scatto', 'number'], ['heart', 'Cuore', 'number'], ['iron', 'Ferro', 'number'],
  ['shadow', 'Ombra', 'number'], ['wits', 'Ingegno', 'number'],
  ['health', 'Salute', 'number'], ['spirit', 'Spirito', 'number'], ['supply', 'Provviste', 'number'],
  ['slancio', 'Slancio', 'number'], ['morto', 'Stato', 'death'],
  ['inventario', 'Inventario (una voce per riga)', 'list']
];
let editPartyAdventureId = null;
let editPartyBaseline = null;
let editPartyLoadSequence = 0;
let editPartyFields = EDIT_CHARACTER_FIELDS;

async function loadEditableCharacter() {
  const sequence = ++editPartyLoadSequence;
  const button = document.getElementById('editPartySave');
  const container = document.getElementById('editPartyFields');
  const error = document.getElementById('editPartyError');
  button.disabled = true;
  editPartyBaseline = null;
  container.replaceChildren();
  error.textContent = '';
  try {
    const result = await api('/api/adventure/character-edit', {
      operation:'load', adventure_id:editPartyAdventureId, character:document.getElementById('editPartyCharacter').value
    }, false);
    if (sequence !== editPartyLoadSequence || !document.getElementById('editPartyDialog').open) return;
    editPartyBaseline = result.values;
    editPartyFields = result.engine === 'ironsworn' ? EDIT_IRONSWORN_FIELDS : EDIT_CHARACTER_FIELDS;
    editPartyFields.forEach(([field, title, type]) => {
      const label = document.createElement('label');
      label.htmlFor = `edit-field-${field}`;
      label.textContent = title;
      const input = document.createElement(type === 'list' || type === 'json' ? 'textarea' : type === 'death' || type === 'alignment' ? 'select' : 'input');
      input.id = label.htmlFor;
      if (type === 'number') { input.type = 'number'; input.step = '1'; input.required = true; }
      if (type === 'death' || type === 'alignment') {
        const options = type === 'death' ? [['false', 'Non deceduto'], ['true', 'Deceduto']] : ['Legale', 'Neutrale', 'Caotico'].map(value => [value, value]);
        options.forEach(([value, text]) => input.add(new Option(text, value)));
      }
      input.value = type === 'list' ? result.values[field].join('\n') : type === 'json' ? JSON.stringify(result.values[field]) : String(result.values[field]);
      container.append(label, input);
    });
    button.disabled = false;
  } catch(e) { if (sequence === editPartyLoadSequence) error.textContent = e.message; }
}

document.getElementById('editPartyBtn').onclick = () => {
  const adventure = state?.adventures.find(item => item.id === activeId && item.joined && item.can_delete);
  if (!adventure) return;
  editPartyAdventureId = adventure.id;
  const select = document.getElementById('editPartyCharacter');
  select.replaceChildren(...adventure.party.map(name => new Option(name, name)));
  closeSidebar();
  document.getElementById('editPartyDialog').showModal();
  loadEditableCharacter();
};
document.getElementById('editPartyCharacter').onchange = loadEditableCharacter;
document.getElementById('editPartyCancel').onclick = () => document.getElementById('editPartyDialog').close();
document.getElementById('editPartyDialog').addEventListener('close', () => { editPartyLoadSequence++; editPartyBaseline = null; });
document.getElementById('editPartyForm').onsubmit = async event => {
  event.preventDefault();
  if (!editPartyBaseline) return;
  const button = document.getElementById('editPartySave');
  const error = document.getElementById('editPartyError');
  try {
    const changes = {};
    for (const [field, , type] of editPartyFields) {
      const raw = document.getElementById(`edit-field-${field}`).value;
      let value;
      if (type === 'number') {
        if (!/^-?\d+$/.test(raw) || !Number.isSafeInteger(Number(raw))) throw new Error(`Inserisci un intero valido per ${field}.`);
        value = Number(raw);
      } else if (type === 'death') value = raw === 'true';
      else if (type === 'list') value = raw.split('\n').map(item => item.trim()).filter(Boolean);
      else if (type === 'json') {
        try { value = JSON.parse(raw); } catch { throw new Error('Il JSON degli slot usati non è valido.'); }
      } else value = raw;
      if (JSON.stringify(value) !== JSON.stringify(editPartyBaseline[field])) changes[field] = value;
    }
    if (!Object.keys(changes).length) throw new Error('Nessuna modifica da salvare.');
    button.disabled = true;
    document.getElementById('editPartyCharacter').disabled = true;
    await api('/api/adventure/character-edit', {
      operation:'save', adventure_id:editPartyAdventureId, character:document.getElementById('editPartyCharacter').value,
      baseline:editPartyBaseline, changes
    });
    document.getElementById('editPartyDialog').close();
    await refresh(true);
    document.getElementById('output').textContent = 'Correzioni salvate.';
  } catch(e) { error.textContent = e.message; }
  finally {
    document.getElementById('editPartyCharacter').disabled = false;
    if (editPartyBaseline) button.disabled = false;
  }
};

document.getElementById('storyPrevious').onclick = () => {
  if (storyPageIndex > 0) {
    storyPageIndex--;
    renderActive(false);
    document.getElementById('messages').scrollTop = 0;
  }
};
document.getElementById('storyNext').onclick = () => {
  const adventure = state?.adventures.find(item => item.id === activeId && item.joined);
  if (adventure) {
    const pages = paginateStory(adventure.storia, document.getElementById('messages'));
    if (storyPageIndex < pages.length - 1) {
      storyPageIndex++;
      renderActive(false);
      document.getElementById('messages').scrollTop = 0;
    }
  }
};

async function advanceCharacterLevel(button) {
  const name = button.dataset.character;
  const adventureId = activeId;
  button.disabled = true;
  try {
    const result = await api('/api/action', {adventure_id:adventureId, action:`${name}: /livello`});
    await refresh();
    openDrawer(`Avanzamento - ${name}`, result.output || 'Nessun avanzamento disponibile.');
  } catch(e) {
    document.getElementById('output').textContent = e.message;
    button.disabled = false;
  }
}

const advanceDialog = document.getElementById('ironswornAdvanceDialog');
const advanceMessage = document.getElementById('ironswornAdvanceMessage');
const advanceBalance = document.getElementById('ironswornAdvanceBalance');
const upgradeFields = document.getElementById('ironswornUpgradeFields');
const buyFields = document.getElementById('ironswornBuyFields');
const upgradeAsset = document.getElementById('ironswornUpgradeAsset');
const upgradeAbility = document.getElementById('ironswornUpgradeAbility');
const buyAsset = document.getElementById('ironswornBuyAsset');
const upgradeSubmit = document.getElementById('ironswornUpgradeSubmit');
const buySubmit = document.getElementById('ironswornBuySubmit');
const advanceClose = document.getElementById('ironswornAdvanceClose');
let advancement = null;
let advancementRequest = 0;
let spendingXp = false;

function updateAdvancementChoices() {
  const asset = advancement.asset.find(item => item.id === upgradeAsset.value);
  const ability = asset?.abilita[upgradeAbility.value];
  document.getElementById('ironswornUpgradeDescription').textContent = ability?.testo || '';
  document.getElementById('ironswornBuyDescription').textContent =
    state.ironsworn.options.asset.find(item => item.id === buyAsset.value)?.descrizione || '';
  upgradeSubmit.disabled = spendingXp || !ability || advancement.xp < advancement.costo_abilita;
  buySubmit.disabled = spendingXp || !buyAsset.value || advancement.xp < advancement.costo_asset;
}

upgradeAsset.onchange = () => {
  const asset = advancement.asset.find(item => item.id === upgradeAsset.value);
  upgradeAbility.replaceChildren(new Option('Seleziona un’abilità', ''));
  asset?.abilita.forEach((ability, index) => {
    if (!ability.attiva) upgradeAbility.add(new Option(`Abilità ${index + 1}`, index));
  });
  upgradeAbility.disabled = !asset;
  updateAdvancementChoices();
};
upgradeAbility.onchange = buyAsset.onchange = updateAdvancementChoices;

function renderIronswornAdvancement(details) {
  advancement = details;
  advanceBalance.textContent = `${details.xp} XP disponibili`;
  upgradeSubmit.textContent = `Sblocca abilità · ${details.costo_abilita} XP`;
  buySubmit.textContent = `Acquisisci vantaggio · ${details.costo_asset} XP`;
  const upgradable = details.asset.filter(asset => asset.abilita.some(ability => !ability.attiva));
  upgradeAsset.replaceChildren(new Option(upgradable.length ? 'Seleziona un vantaggio' : 'Nessuna abilità da sbloccare', ''));
  upgradable.forEach(asset => upgradeAsset.add(new Option(asset.nome, asset.id)));
  const owned = new Set(details.asset.map(asset => asset.id));
  buyAsset.innerHTML = '<option value="">Seleziona un vantaggio</option>' +
    ironswornAssetOptions(state.ironsworn.options.asset.filter(asset => !owned.has(asset.id)));
  upgradeFields.hidden = buyFields.hidden = false;
  upgradeAsset.onchange();
}

function bindIronswornAdvancement(root) {
  root.querySelectorAll('.level-up-button').forEach(button => {
    button.onclick = () => openIronswornAdvancement(button.dataset.character);
  });
}

async function openIronswornAdvancement(name) {
  const request = ++advancementRequest;
  advanceDialog.querySelector('h2').textContent = `Avanzamento di ${name}`;
  advanceBalance.textContent = 'Caricamento…';
  advanceMessage.textContent = '';
  upgradeFields.hidden = buyFields.hidden = true;
  closeSidebar();
  advanceDialog.showModal();
  try {
    const result = await api('/api/ironsworn/character/advance', {character:name, operation:'load'});
    if (advanceDialog.open && request === advancementRequest) renderIronswornAdvancement(result.advancement);
  } catch (error) {
    if (advanceDialog.open && request === advancementRequest) advanceBalance.textContent = error.message;
  }
}

advanceClose.onclick = () => advanceDialog.close();
advanceDialog.addEventListener('cancel', event => { if (spendingXp) event.preventDefault(); });
document.getElementById('ironswornAdvanceForm').onsubmit = async event => {
  event.preventDefault();
  const submit = event.submitter;
  if (!submit || submit.disabled || spendingXp) return;
  const operation = submit.value;
  const payload = {character:advancement.nome, operation, asset:buyAsset.value};
  if (operation === 'upgrade') {
    payload.asset = upgradeAsset.value;
    payload.ability = Number(upgradeAbility.value);
  }
  spendingXp = advanceClose.disabled = true;
  updateAdvancementChoices();
  advanceMessage.textContent = '';
  try {
    const result = await api('/api/ironsworn/character/advance', payload);
    renderIronswornAdvancement(result.advancement);
    advanceMessage.textContent = operation === 'upgrade' ? 'Abilità sbloccata.' : 'Carta aggiunta.';
    await refresh(true).catch(reportPollingError);
  } catch (error) {
    advanceMessage.textContent = error.message;
  } finally {
    spendingXp = advanceClose.disabled = false;
    updateAdvancementChoices();
  }
};

async function showCharacterDrawer(name, title, command, loading, emptyMessage) {
  openDrawer(title, loading, name, command);
  const requestId = drawerRequestId;
  try {
    const result = await api('/api/action', {
      adventure_id:activeId,
      action:`${command} ${name}`
    });
    if (requestId === drawerRequestId) document.getElementById('inventoryContent').textContent = result.output || emptyMessage;
  } catch(e) {
    if (requestId === drawerRequestId) document.getElementById('inventoryContent').textContent = e.message;
  }
}

async function showMagic(name) {
  if (document.body.classList.contains('inventory-open') && activeInventoryName === name && activeDrawerCommand === '/magia') {
    closeInventory();
    return;
  }
  await showCharacterDrawer(name, `Incantesimi - ${name}`, '/magia', 'Caricamento incantesimi...', 'Nessun incantesimo disponibile.');
}

function renderCharacterMarkup(container, markup) {
  // Keep the tap target attached when polling returns the same character cards.
  if (renderedCharacterMarkup.get(container) === markup) return;
  container.innerHTML = markup;
  renderedCharacterMarkup.set(container, markup);
}

function bindCharacterSheets(container) {
  container.querySelectorAll('.character-sheet').forEach(button => {
    button.onclick = () => showCharacterSheet(button.dataset.character);
  });
}

function showIronswornSheet(character) {
  const content = document.createDocumentFragment();
  const stats = document.createElement('dl');
  stats.className = 'ironsworn-sheet-stats';
  stats.innerHTML = state.ironsworn.options.statistiche.map(({key, nome}) =>
    `<div><dt>${ironswornStatIcon(key)}${escapeHtml(nome)}</dt><dd>${escapeHtml(character.statistiche[key])}</dd></div>`
  ).join('');
  content.append(character.origine, stats, character.riepilogo.split('\n').slice(1).join('\n'));
  const adventureId = activeId;
  const canAct = [...actionActor.options].some(option => option.value === character.nome);
  const actionButton = ({label, command}, combat = false) => {
    const control = document.createElement(canAct ? 'button' : 'span');
    control.textContent = label;
    control.title = command;
    if (canAct) {
      control.type = 'button';
      control.className = 'secondary';
      control.onclick = () => {
        if (activeId !== adventureId || ![...actionActor.options].some(option => option.value === character.nome)) return;
        const latest = activeOnlineAdventure()?.schede_ironsworn?.find(sheet => sheet.nome === character.nome);
        if (combat && latest && !latest.comandi_combattimento?.some(group =>
          group.options.some(option => option.command === command)
        )) {
          showIronswornSheet(latest);
          return;
        }
        actionActor.value = character.nome;
        selectedActors.set(adventureId, character.nome);
        const input = document.getElementById('action');
        input.value = command;
        closeInventory();
        input.focus();
      };
    }
    return control;
  };
  if (character.comandi_combattimento?.length || character.iniziativa) {
    const commands = document.createElement('section');
    commands.className = 'ironsworn-ability-commands';
    const heading = document.createElement('h3');
    heading.textContent = 'Mosse di combattimento';
    const status = document.createElement('p');
    status.textContent = {
      personaggio: 'Hai l’iniziativa.',
      nemico: 'Il nemico ha l’iniziativa.',
      fuori: 'Lo scontro è terminato. Puoi iniziarne un altro.',
      scelta: 'Risolvi il tiro o la scelta in sospeso per continuare.',
    }[character.iniziativa] || 'Iniziativa da stabilire. Scegli la mossa in base alla scena.';
    commands.append(heading, status);
    for (const group of character.comandi_combattimento || []) {
      if (group.options.length === 1) {
        const [option] = group.options;
        const row = document.createElement('p');
        row.append(actionButton({label: `${group.label} · ${option.label.split(' · ')[0]}`, command: option.command}, true));
        commands.append(row);
        continue;
      }
      const details = document.createElement('details');
      const summary = document.createElement('summary');
      summary.textContent = group.label;
      const list = document.createElement('ul');
      for (const option of group.options) {
        const item = document.createElement('li');
        item.append(actionButton(option, true));
        list.append(item);
      }
      details.append(summary, list);
      commands.append(details);
    }
    content.append(commands);
  }
  if (character.vantaggi?.length) {
    const assets = document.createElement('section');
    assets.className = 'ironsworn-ability-commands';
    const heading = document.createElement('h3');
    heading.textContent = 'Vantaggi e abilità';
    assets.append(heading);
    for (const asset of character.vantaggi) {
      const details = document.createElement('details');
      const name = document.createElement('summary');
      name.textContent = asset.nome;
      const abilities = document.createElement('ul');
      const lockedAbilities = document.createElement('ul');
      for (const ability of asset.abilita) {
        const item = document.createElement('li');
        item.textContent = ability.testo;
        (ability.attiva ? abilities : lockedAbilities).append(item);
      }
      details.append(name);
      if (abilities.childElementCount) details.append(abilities);
      if (asset.azione && character.iniziativa !== 'scelta') {
        const button = actionButton(asset.azione);
        details.append(button);
        if (asset.azione.blocco) {
          button.disabled = true;
          const reason = document.createElement('p');
          reason.textContent = asset.azione.blocco;
          details.append(reason);
        }
      }
      if (lockedAbilities.childElementCount) {
        const locked = document.createElement('details');
        const title = document.createElement('summary');
        title.textContent = 'Abilità da sbloccare';
        locked.open = !abilities.childElementCount;
        locked.append(title, lockedAbilities);
        details.append(locked);
      }
      assets.append(details);
    }
    content.append(assets);
  } else if (character.abilita_sbloccate) {
    content.append('\n\n', character.abilita_sbloccate);
  }
  openDrawer(`Scheda — ${character.nome}`, content);
}

function characterSheetText(character) {
  const stats = character.caratteristiche;
  const spells = character.incantesimi;
  const lines = [
    `${character.classe} · ${character.razza} · Livello ${character.livello} · ${character.allineamento}`,
    `PF ${character.pf_attuali}/${character.pf_max} · CA ${character.ca} · PE ${character.pe} · MO ${character.mo}`,
    '',
    `Forza ${stats.forza} · Intelligenza ${stats.intelligenza} · Saggezza ${stats.saggezza}`,
    `Destrezza ${stats.destrezza} · Costituzione ${stats.costituzione} · Carisma ${stats.carisma}`,
  ];
  if (character.attacco) lines.push('', character.attacco);
  if (character.classe === 'Ladro' && character.abilita_classe) lines.push('', character.abilita_classe);
  if (Object.keys(spells.slot).length) {
    lines.push('', 'Incantesimi', `Preparati: ${spells.preparati.join(', ') || 'nessuno'}`);
    for (const [circle, total] of Object.entries(spells.slot)) {
      lines.push(`Cerchio ${circle}: ${spells.usati[circle] || 0}/${total} slot usati`);
    }
  }
  return lines.join('\n');
}

function showCharacterSheet(name) {
  if (engineMode === 'ironsworn') {
    const sheet = activeOnlineAdventure()?.schede_ironsworn?.find(item =>
      item.nome === name && item.owned_by_current_user
    );
    if (sheet) showIronswornSheet(sheet);
    return;
  }
  const character = state?.owned_characters?.find(item => item.nome === name);
  if (character) openDrawer(`Scheda — ${name}`, characterSheetText(character), name, '/scheda');
}

function showInventory(name) {
  if (activeInventoryName === name && activeDrawerCommand === '/inventario') {
    closeInventory();
    return;
  }
  if (engineMode === 'ironsworn') {
    const character = state?.ironsworn?.characters.find(item => item.nome === name);
    if (character) {
      openDrawer(`Inventario — ${name}`, character.inventario?.join('\n') || 'Inventario vuoto.', name, '/inventario');
    }
    return;
  }
  const character = state?.owned_characters?.find(item => item.nome === name);
  if (character) openDrawer(`Inventario - ${name}`, character.inventario || 'Inventario vuoto.', name, '/inventario');
}

function syncCharacterDrawer() {
  if (activeDrawerCommand !== '/scheda' && activeDrawerCommand !== '/inventario') return;
  const adventure = activeOnlineAdventure();
  if (engineMode === 'ironsworn' && activeDrawerCommand === '/inventario') {
    const character = state.ironsworn.characters.find(item => item.nome === activeInventoryName);
    if (!character || !adventure?.party.some(name => name.toLocaleLowerCase() === character.nome.toLocaleLowerCase())) {
      closeInventory();
      return;
    }
    const content = document.getElementById('inventoryContent');
    const text = character.inventario?.join('\n') || 'Inventario vuoto.';
    if (content.textContent !== text) content.textContent = text;
    return;
  }
  const character = state.owned_characters.find(item => item.nome === activeInventoryName);
  if (!character || (activeDrawerCommand === '/inventario' &&
      !adventure?.party.some(name => name.toLocaleLowerCase() === character.nome.toLocaleLowerCase()))) {
    closeInventory();
    return;
  }
  const content = document.getElementById('inventoryContent');
  const text = activeDrawerCommand === '/scheda'
    ? characterSheetText(character) : character.inventario || 'Inventario vuoto.';
  if (content.textContent !== text) content.textContent = text;
}

async function openDiary() {
  const adventure = state?.adventures.find(item => item.id === activeId && item.joined);
  if (!adventure) return;
  closeSidebar();
  closeInventory();
  activeDiaryAdventureId = adventure.id;
  document.getElementById('diaryTitle').textContent = `Diario — ${adventure.titolo}`;
  document.getElementById('diaryAdventureTitle').textContent = 'Annotazioni condivise con il gruppo.';
  document.getElementById('diaryNoteInput').value = '';
  document.getElementById('diaryMessage').textContent = '';
  document.getElementById('diaryDialog').showModal();
  await loadDiaryNotes(adventure.id);
}

async function loadDiaryNotes(adventureId) {
  const list = document.getElementById('diaryNotes');
  list.textContent = 'Caricamento annotazioni...';
  try {
    const result = await api('/api/diary', {operation:'list', adventure_id:adventureId});
    if (activeDiaryAdventureId !== adventureId) return;
    renderDiaryNotes(result.notes, adventureId);
  } catch(e) {
    if (activeDiaryAdventureId === adventureId) {
      list.replaceChildren();
      document.getElementById('diaryMessage').textContent = e.message;
    }
  }
}

function renderDiaryNotes(notes, adventureId) {
  const list = document.getElementById('diaryNotes');
  list.replaceChildren();
  if (!notes.length) {
    const empty = document.createElement('li');
    empty.className = 'muted';
    empty.textContent = 'Nessuna annotazione salvata.';
    list.appendChild(empty);
    return;
  }
  notes.forEach(note => {
    const item = document.createElement('li');
    item.className = 'diary-note';
    const content = document.createElement('div');
    content.className = 'diary-note-content';
    const timestamp = document.createElement('time');
    timestamp.className = 'diary-note-time';
    timestamp.textContent = note.timestamp;
    const text = document.createElement('div');
    text.textContent = note.testo;
    content.append(timestamp, text);
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'danger diary-note-delete';
    remove.textContent = 'Elimina';
    remove.setAttribute('aria-label', 'Elimina annotazione');
    remove.onclick = async () => {
      if (!confirm('Eliminare questa annotazione dal diario?')) return;
      remove.disabled = true;
      try {
        const result = await api('/api/diary', {
          operation:'delete',
          adventure_id:adventureId,
          note_id:note.id
        });
        if (activeDiaryAdventureId !== adventureId) return;
        renderDiaryNotes(result.notes, adventureId);
        document.getElementById('diaryMessage').textContent = 'Annotazione eliminata.';
      } catch(e) {
        document.getElementById('diaryMessage').textContent = e.message;
        remove.disabled = false;
      }
    };
    item.append(content, remove);
    list.appendChild(item);
  });
}

async function saveDiaryNote() {
  const adventureId = activeDiaryAdventureId;
  const input = document.getElementById('diaryNoteInput');
  const button = document.getElementById('diarySave');
  const message = document.getElementById('diaryMessage');
  const text = input.value.trim();
  if (!adventureId || !text) {
    message.textContent = 'Scrivi il testo dell’annotazione.';
    return;
  }
  button.disabled = true;
  message.textContent = '';
  try {
    const result = await api('/api/diary', {operation:'add', adventure_id:adventureId, text});
    if (activeDiaryAdventureId !== adventureId) return;
    input.value = '';
    renderDiaryNotes(result.notes, adventureId);
    message.textContent = 'Annotazione salvata.';
  } catch(e) {
    message.textContent = e.message;
  } finally {
    button.disabled = false;
  }
}

const characterDialog = document.getElementById('characterDialog');
const adventureDialog = document.getElementById('adventureDialog');
let newBecmiAdventureId = null;

function openCreationDialog(dialog) {
  dialog.showModal();
  stateRefresh?.abort();
  stateRefresh = null;
}

characterDialog.addEventListener('close', () => refresh().catch(reportPollingError));
adventureDialog.addEventListener('close', async () => {
  const adventureId = newBecmiAdventureId;
  newBecmiAdventureId = null;
  const startingDrawer = drawerRequestId;
  try {
    await refresh();
    if (!adventureId || activeId !== adventureId || actionActor.disabled || drawerRequestId !== startingDrawer) return;
    const choices = state?.adventures.find(item => item.id === adventureId)?.becmi_choices;
    if (choices?.length) showBecmiChoices('Come procedi?', choices, adventureId, 'becmi-scene');
  } catch (error) {
    reportPollingError(error);
  }
});

const createCharButton = document.getElementById('createChar');
const cancelCharButton = document.getElementById('cancelChar');
const characterError = document.getElementById('characterError');
const becmiMethod = document.getElementById('becmiMethod');
const becmiRollFields = document.getElementById('becmiRollFields');
const becmiRollButton = document.getElementById('becmiRollButton');
const becmiRollStatus = document.getElementById('becmiRollStatus');
const becmiAssignments = document.getElementById('becmiAssignments');
let becmiRoll = null;
let characterSaving = false;

function showCharacterError(message = '') {
  characterError.textContent = message;
  characterError.hidden = !message;
}

function updateBecmiAssignments() {
  const selects = [...becmiAssignments.querySelectorAll('select')];
  const used = new Set(selects.map(select => select.value).filter(Boolean));
  for (const select of selects) {
    for (const option of select.options) {
      option.disabled = option.value !== select.value && used.has(option.value);
    }
  }
  createCharButton.disabled = characterSaving || (
    engineMode === 'dnd' && becmiMethod.value !== 'standard' &&
    (!becmiRoll?.tiri || used.size !== becmiRoll.tiri.length)
  );
}

becmiMethod.onchange = () => {
  becmiRollFields.hidden = becmiMethod.value === 'standard';
  showCharacterError();
  updateBecmiAssignments();
};
becmiAssignments.onchange = updateBecmiAssignments;
becmiRollButton.onclick = async () => {
  const pending = {};
  becmiRoll = pending;
  becmiRollButton.disabled = true;
  showCharacterError();
  becmiRollStatus.textContent = 'Tiri in corso…';
  try {
    const roll = await api('/api/character/roll', {}, false);
    if (becmiRoll !== pending || !characterDialog.open) return;
    becmiRoll = roll;
    becmiRollStatus.textContent = `Tiri ottenuti: ${roll.tiri.join(', ')}. Usa ciascun risultato una sola volta.`;
    const options = roll.tiri.map((value, index) => `<option value="${index}">${value} (tiro ${index + 1})</option>`).join('');
    becmiAssignments.innerHTML = roll.caratteristiche.map(attribute => `
      <div>
        <label for="becmi-${escapeHtml(attribute)}">${escapeHtml(attribute[0].toUpperCase() + attribute.slice(1))}</label>
        <select id="becmi-${escapeHtml(attribute)}" data-attribute="${escapeHtml(attribute)}">
          <option value="">Scegli un tiro</option>${options}
        </select>
      </div>
    `).join('');
    if (!becmiRollFields.hidden) becmiAssignments.querySelector('select')?.focus();
    updateBecmiAssignments();
  } catch (error) {
    if (becmiRoll !== pending || !characterDialog.open) return;
    becmiRoll = null;
    becmiRollButton.disabled = false;
    becmiRollStatus.textContent = 'Usa ciascun risultato una sola volta.';
    showCharacterError(error.message);
  }
};

function openCharacterDialog() {
  updateCharEngineFields();
  becmiRoll = null;
  becmiMethod.value = 'standard';
  becmiRollButton.disabled = false;
  becmiRollStatus.textContent = 'Usa ciascun risultato una sola volta.';
  becmiAssignments.replaceChildren();
  becmiMethod.onchange();
  openCreationDialog(characterDialog);
}
document.getElementById('newCharBtn').onclick = openCharacterDialog;
cancelCharButton.onclick = () => characterDialog.close();
characterDialog.addEventListener('cancel', event => {
  if (characterSaving) event.preventDefault();
});
document.getElementById('characterForm').onsubmit = async (event) => {
  event.preventDefault();
  if (createCharButton.disabled) return;
  characterSaving = true;
  cancelCharButton.disabled = true;
  updateBecmiAssignments();
  showCharacterError();
  try {
    if (engineMode === 'ironsworn') {
      const statistiche = {};
      document.querySelectorAll('#ironswornStats select').forEach(select => { statistiche[select.dataset.stat] = parseInt(select.value); });
      await api('/api/ironsworn/character', {
        nome: document.getElementById('charName').value,
        origine: document.getElementById('ironswornCharOrigin').value,
        statistiche,
        asset: [...document.querySelectorAll('.ironsworn-asset')].map(select => select.value)
      });
    } else {
      const payload = {
        nome:document.getElementById('charName').value,
        classe:document.getElementById('charClass').value,
        razza:document.getElementById('charRace').value,
        allineamento:document.getElementById('charAlignment').value,
        livello:parseInt(document.getElementById('charLevel').value || '1'),
        metodo:becmiMethod.value
      };
      if (payload.metodo !== 'standard') {
        payload.tiri = becmiRoll.tiri;
        payload.firma = becmiRoll.firma;
        payload.assegnazione = Object.fromEntries([...becmiAssignments.querySelectorAll('select')].map(select =>
          [select.dataset.attribute, becmiRoll.tiri[Number(select.value)]]
        ));
      }
      await api('/api/character', payload);
    }
    characterDialog.close();
    if (!firstGame.hidden && firstGameStep === 'character') showFirstGameStep('adventure');
    document.getElementById('charName').value = '';
  } catch (error) {
    showCharacterError(error.message);
  } finally {
    characterSaving = false;
    cancelCharButton.disabled = false;
    updateBecmiAssignments();
  }
};

document.getElementById('newBtn').onclick = () => {
  if (!charactersForEngine(engineMode).length) { alert('Crea prima almeno un personaggio.'); return; }
  document.getElementById('advEngine').value = engineMode;
  document.getElementById('advMode').value = engineMode === 'ironsworn' ? 'classica' : 'interattiva';
  document.getElementById('advEngineLabel').textContent = engineMode === 'ironsworn' ? 'Ironsworn' : 'BECMI';
  updateModuleOptions();
  updatePartyOptions();
  document.querySelectorAll('#additionalRulesOptions input').forEach(input => { input.checked = false; });
  openCreationDialog(adventureDialog);
};
const createAdventureButton = document.getElementById('createAdv');
const cancelAdventureButton = document.getElementById('cancelAdv');
adventureDialog.addEventListener('cancel', event => {
  if (createAdventureButton.disabled) event.preventDefault();
});
createAdventureButton.onclick = async (event) => {
  event.preventDefault();
  if (createAdventureButton.disabled) return;
  const select = document.getElementById('advParty');
  const party = [...select.selectedOptions].map(o => o.value);
  if (!party.length) { alert('Seleziona almeno un personaggio.'); return; }
  const send = document.getElementById('sendBtn');
  createAdventureButton.disabled = true;
  cancelAdventureButton.disabled = true;
  send.disabled = true;
  try {
    const result = await api('/api/adventure',{
      titolo:document.getElementById('advTitle').value,
      party,
      motore:document.getElementById('advEngine').value,
      modulo:document.getElementById('advModule').value,
      modalita:document.getElementById('advMode').value,
      regole_aggiuntive:[...document.querySelectorAll('#additionalRulesOptions input:checked')].map(input => input.value)
    });
    activeId = result.adventure.id;
    dismissFirstGame();
    autoSelectAdventure = true;
    engineMode = document.getElementById('advEngine').value;
    saveEngineMode();
    if (result.adventure.becmi_choices?.length) newBecmiAdventureId = result.adventure.id;
    adventureDialog.close();
  } catch(e) { alert(e.message); }
  finally {
    createAdventureButton.disabled = false;
    cancelAdventureButton.disabled = false;
    send.disabled = false;
  }
};

const sendButton = document.getElementById('sendBtn');
sendButton.onclick = sendAction;
document.getElementById('action').addEventListener('keydown', event => {
  if (mobileSidebar.matches || event.isComposing || event.key !== 'Enter' ||
      !event.ctrlKey || event.shiftKey || event.altKey || event.metaKey) return;
  event.preventDefault();
  if (!event.repeat) sendButton.click();
});
function isExportCommand(action) {
  const command = action.trim().toLowerCase().replace(/\s+/g, ' ');
  return command === '/help pdf' || command === '/comandi pdf' || command.startsWith('/esporta') ||
    command === '/scheda pdf' || command === '/schedapdf' || command.startsWith('/mappa pdf') ||
    command.startsWith('/mappapdf') || command === '/export mappa' || command.startsWith('/export ') ||
    command === '/salva_cronaca';
}

async function downloadExport(command) {
  const generation = sessionGeneration;
  const response = await fetch('/api/export', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({adventure_id:activeId, command})
  });
  handleUnauthorized(response, generation);
  if (!response.ok) {
    const result = await response.json().catch(() => ({}));
    throw new Error(result.error || `Errore HTTP ${response.status}`);
  }
  const blob = await response.blob();
  const disposition = response.headers.get('Content-Disposition') || '';
  const encodedName = disposition.match(/filename\*=UTF-8''([^;]+)/i)?.[1];
  const filename = encodedName ? decodeURIComponent(encodedName) : 'esportazione';
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  return filename;
}

function appendIronswornAction(content, label, action, actor, adventureId, accessibleLabel = label) {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'secondary';
  button.textContent = label;
  button.setAttribute('aria-label', accessibleLabel);
  if (action === '/riprendi') button.dataset.resumeNarration = label;
  button.onclick = () => {
    if (activeId === adventureId) return sendAction({action, actor});
  };
  content.append(button);
}

const ironswornActionDice = ['Dado azione (d6)', 'Primo dado sfida (d10)', 'Secondo dado sfida (d10)'];

function showArcherReroll(result, adventureId) {
  const {id, dice} = result.reroll_choice;
  const form = document.createElement('form');
  form.className = 'ironsworn-archer-reroll';
  const choices = document.createElement('fieldset');
  const legend = document.createElement('legend');
  legend.textContent = 'Dadi da ritirare';
  choices.append(legend);
  const summary = document.createElement('p');
  summary.textContent = result.output;
  const confirm = document.createElement('button');
  confirm.textContent = 'Ritira i dadi selezionati';
  confirm.disabled = true;
  const inputs = dice.map((value, index) => {
    const row = document.createElement('div');
    const label = document.createElement('label');
    const input = document.createElement('input');
    input.type = 'checkbox';
    label.append(input, ` ${ironswornActionDice[index]} · ${value}`);
    row.append(label);
    choices.append(row);
    return input;
  });
  choices.onchange = () => { confirm.disabled = !inputs.some(input => input.checked); };
  const actions = document.createElement('div');
  actions.className = 'ironsworn-archer-actions';
  actions.append(confirm);
  appendIronswornAction(actions, 'Mantieni tutti i dadi', `/ritiroarciere 0 ${id}`, result.track_actor, adventureId);
  form.append(summary, choices, actions);
  form.onsubmit = (event) => {
    event.preventDefault();
    const mask = inputs.reduce((value, input, index) => value | (input.checked ? 1 << index : 0), 0);
    if (activeId === adventureId && mask) return sendAction({action: `/ritiroarciere ${mask} ${id}`, actor: result.track_actor});
  };
  openDrawer('Raffica di Arciere', form, null, '/ritiroarciere');
}

function showBecmiChoices(title, options, adventureId, kind, actor, message) {
  const content = document.createDocumentFragment();
  const list = document.createElement('div');
  list.className = 'becmi-choices';
  const status = document.createElement('p');
  status.setAttribute('role', 'status');
  status.hidden = !message;
  status.textContent = message || '';
  content.append(list, status);
  async function submit(option, action) {
    if (activeId !== adventureId) return;
    status.hidden = true;
    await sendAction({...option, action, actor});
    if (activeDrawerCommand === kind && status.isConnected) {
      status.textContent = document.getElementById('output').textContent;
      status.hidden = !status.textContent;
    }
  }
  for (const option of options) {
    const button = document.createElement('button');
    button.className = 'secondary';
    button.textContent = option.label;
    if (!option.field) {
      button.type = 'button';
      button.onclick = () => submit(option, option.action);
      list.append(button);
      continue;
    }
    const {label, max, separator = ' '} = option.field;
    const details = document.createElement('details');
    const summary = document.createElement('summary');
    summary.textContent = option.label;
    const form = document.createElement('form');
    const prompt = document.createElement('label');
    const field = document.createElement('input');
    if (max === undefined) {
      field.maxLength = 160;
      button.textContent = 'Lancia';
    } else {
      field.type = 'number';
      field.min = 0;
      field.max = max;
      field.value = Math.min(1, max);
      field.required = true;
      button.textContent = 'Conferma';
    }
    prompt.append(label, field);
    form.append(prompt, button);
    form.onsubmit = (event) => {
      event.preventDefault();
      const value = field.value.trim();
      return submit(option, option.action + (value ? separator + value : ''));
    };
    details.append(summary, form);
    list.append(details);
  }
  if (kind === 'becmi-scene') {
    const custom = document.createElement('button');
    custom.type = 'button';
    custom.className = 'secondary';
    custom.textContent = 'Scrivi un’altra azione';
    custom.onclick = () => {
      closeInventory();
      document.getElementById('action').focus();
    };
    list.append(custom);
  }
  openDrawer(title, content, null, kind);
}

function confirmTrackSuggestion(suggestion, adventureId) {
  const actor = actionActor.value;
  const content = document.createDocumentFragment();
  const summary = document.createElement('p');
  summary.textContent = suggestion.label;
  const confirm = document.createElement('button');
  confirm.type = 'button';
  confirm.textContent = 'Conferma';
  confirm.onclick = () => {
    if (activeId === adventureId) return sendAction({...suggestion, actor});
  };
  const cancel = document.createElement('button');
  cancel.type = 'button';
  cancel.className = 'secondary';
  cancel.textContent = 'Annulla';
  cancel.onclick = closeInventory;
  const reject = document.createElement('button');
  reject.type = 'button';
  reject.className = 'secondary';
  reject.textContent = 'Rifiuta proposta';
  reject.onclick = () => {
    if (activeId === adventureId) return sendAction({...suggestion, actor, reject: true});
  };
  content.append(summary, confirm, cancel, reject);
  openDrawer('Conferma modifica della traccia', content);
}

function showProgressTracks(tracks, actor, adventureId, title) {
  const content = document.createDocumentFragment();
  const vows = document.createElement('section');
  const otherTracks = document.createElement('section');
  if (!tracks.length) content.append('Nessuna traccia di progresso.');
  for (const track of tracks) {
    const row = document.createElement('article');
    row.className = 'progress-track';
    const name = document.createElement('strong');
    name.textContent = track.name;
    const details = document.createElement('p');
    details.textContent = `${track.kind_label ?? (track.kind === 'voto' ? 'giuramento' : track.kind)} · ${track.rank} · ${track.progress}/10${track.abandoned ? ' · Abbandonata' : track.completed ? ' · Completata' : ''}`;
    row.append(name, details);
    if (track.vow_pending) details.textContent += ' · Fallimento: scelta in sospeso';
    if (track.vow_choice) {
      appendIronswornAction(row, 'Rinnova il giuramento', `/esitogiuramento ${track.id} rinnova ${track.vow_choice}`, actor, adventureId);
      appendIronswornAction(row, 'Rinuncia al giuramento', `/esitogiuramento ${track.id} rinuncia ${track.vow_choice}`, actor, adventureId);
    }
    if (track.can_mark) {
      appendIronswornAction(row, 'Segna progresso', `/segna ${track.id}`, actor, adventureId, `Segna progresso su ${track.name}`);
    }
    if (track.kind === 'combattimento' && !track.completed && !track.can_complete) {
      details.textContent += ' · Per finire la lotta serve un successo forte nella mossa precedente.';
    }
    if (track.can_complete) {
      const label = {
        voto: 'Completa il giuramento',
        viaggio: 'Raggiungi la destinazione',
        combattimento: 'Poni fine allo scontro',
      }[track.kind];
      appendIronswornAction(row, label, `/completa ${track.id}`, actor, adventureId, `${label}: ${track.name}`);
    }
    (track.kind === 'voto' ? vows : otherTracks).append(row);
  }
  for (const [group, label] of [[vows, 'Giuramenti'], [otherTracks, 'Altre tracce']]) {
    if (!group.childElementCount) continue;
    group.className = 'progress-track-group';
    const heading = document.createElement('h3');
    heading.textContent = label;
    group.prepend(heading);
    content.append(group);
  }
  openDrawer(title, content);
}

function showIronswornMoves(moves, actor, adventureId) {
  const list = document.createElement('div');
  list.className = 'ironsworn-moves';
  for (const move of moves) {
    const row = document.createElement('div');
    const info = document.createElement('div');
    const name = document.createElement('strong');
    name.textContent = move.name;
    const type = document.createElement('small');
    type.textContent = [move.type, move.note].filter(Boolean).join(' · ');
    info.append(name, type);
    row.append(info);
    list.append(row);
    if (!move.command && !move.advance) continue;
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'secondary';
    button.textContent = move.button || 'Invia';
    button.setAttribute('aria-label', button.textContent + ' · ' + move.name);
    row.append(button);
    const fields = [];
    if (move.choices) {
      const select = document.createElement('select');
      select.add(new Option(move.field, ''));
      for (const value of move.choices) select.add(new Option(value.replaceAll('_', ' '), value));
      select.setAttribute('aria-label', move.field + ' · ' + move.name);
      fields.push(select);
    }
    if (move.input) {
      const input = document.createElement('input');
      input.type = move.command === '/giuramento' ? 'text' : 'number';
      if (input.type === 'number') input.min = '1';
      input.placeholder = move.input;
      input.setAttribute('aria-label', move.input);
      fields.push(input);
    }
    const update = () => {
      button.disabled = fields.some(field => !field.value.trim() || !field.validity.valid);
    };
    for (const field of fields) {
      field.oninput = field.onchange = update;
      row.append(field);
    }
    update();
    button.onclick = () => {
      if (activeId !== adventureId || button.disabled || document.getElementById('sendBtn').disabled) return;
      closeInventory();
      if (move.advance) return openIronswornAdvancement(actor);
      const args = fields.map(field => field.value.trim());
      if (move.command === '/giuramento') args[1] = "'" + args[1].replaceAll("'", "'\\''") + "'";
      return sendAction({action: [move.command, ...args].join(' '), actor});
    };
  }
  openDrawer('Mosse di ' + actor, list, null, '/mosse');
}

function showCorrection({actor, baseline, current, values}, adventureId) {
  const form = document.createElement('form');
  const help = document.createElement('p');
  help.textContent = 'Controlla i valori finali. I danni già registrati non vanno sottratti di nuovo.';
  form.append(help);
  const fields = {};
  const labels = {luogo:'Posizione', situazione:'Situazione', presenti:'PNG presenti (separati da virgole)',
    health:'Salute', spirit:'Spirito', slancio:'Slancio'};
  for (const [name, title] of Object.entries(labels)) {
    const label = document.createElement('label');
    const input = document.createElement('input');
    input.name = name;
    if (typeof current[name] === 'number') {
      input.type = 'number';
      input.min = name === 'slancio' ? -6 : 0;
      input.max = name === 'slancio' ? 10 : 5;
      input.required = true;
    } else {
      input.maxLength = 360;
    }
    input.value = values[name];
    fields[name] = input;
    label.append(title + ' · ora ' + (current[name] === '' ? '—' : current[name]), input);
    form.append(label);
  }
  const error = document.createElement('p');
  error.setAttribute('role', 'alert');
  const confirm = document.createElement('button');
  confirm.type = 'submit';
  confirm.textContent = 'Conferma rettifica';
  const cancel = document.createElement('button');
  cancel.type = 'button';
  cancel.className = 'secondary';
  cancel.textContent = 'Annulla';
  cancel.onclick = closeInventory;
  form.append(error, confirm, cancel);
  form.onsubmit = async event => {
    event.preventDefault();
    if (activeId !== adventureId || confirm.disabled || !form.reportValidity()) return;
    const changes = {};
    for (const [name, input] of Object.entries(fields)) {
      const value = input.type === 'number' ? input.valueAsNumber : input.value.trim();
      if (value !== current[name]) changes[name] = value;
    }
    if (!Object.keys(changes).length) {
      error.textContent = 'Nessuna modifica da salvare.';
      return;
    }
    if ('luogo' in changes) changes.presenti = fields.presenti.value.trim();
    confirm.disabled = cancel.disabled = true;
    try {
      await api('/api/adventure/character-edit', {adventure_id:adventureId, character:actor,
        operation:'correggi', baseline, changes});
    } catch (e) {
      error.textContent = e.message;
      confirm.disabled = cancel.disabled = false;
      return;
    }
    if (activeId !== adventureId) return;
    if (form.isConnected) closeInventory();
    document.getElementById('output').textContent = 'Rettifica salvata. Il Regista aggiornerà il piano al prossimo turno.';
    await refresh().catch(reportPollingError);
  };
  openDrawer('Rettifica di ' + actor, form, null, 'correggi');
}

async function sendAction(suggestion) {
  if (!activeId) { alert('Seleziona un\'avventura.'); return; }
  const adventureId = activeId;
  const actionInput = document.getElementById('action');
  const proposed = suggestion?.action;
  const action = proposed || actionInput.value.trim();
  if (!action) return;
  const send = document.getElementById('sendBtn');
  if (send.disabled) return;
  const startingDrawer = drawerRequestId;
  const resuming = action.toLowerCase() === '/riprendi';
  const resumeButtons = resuming ? document.querySelectorAll('[data-resume-narration]') : [];
  for (const button of resumeButtons) {
    button.disabled = true;
    button.setAttribute('aria-busy', 'true');
    button.textContent = 'Ripresa in corso…';
  }
  const previousBecmiChoice = state?.adventures.find(item => item.id === adventureId)?.becmi_choices?.[0]?.id;
  send.disabled = true;
  document.getElementById('output').textContent = isExportCommand(action) ? 'Preparazione del download...' : 'Il Dungeon Master sta valutando...';
  try {
    if (isExportCommand(action)) {
      const filename = await downloadExport(action);
      if (activeId !== adventureId) return;
      actionInput.value = '';
      document.getElementById('output').textContent = '';
      openDrawer('Esportazione', `Download avviato: ${filename}`);
      return;
    }
    const payload = {
      adventure_id:adventureId, action, actor:suggestion?.actor || actionActor.value,
      group:!actionActor.disabled && actionActor.value === '',
      suggestion_id:proposed ? suggestion.id : undefined,
      reject_suggestion:suggestion?.reject || undefined
    };
    let result = await api('/api/action', payload);
    let values = [];
    while (result.roll_required) {
      if (activeId !== payload.adventure_id) return;
      document.getElementById('output').textContent = '';
      const rolled = await requestManualDice(result.roll_required);
      if (!rolled || activeId !== payload.adventure_id) return;
      values = values.concat(rolled);
      document.getElementById('output').textContent = 'Il Dungeon Master sta valutando...';
      result = await api('/api/action', {...payload, manual_roll:{id:result.roll_required.id, values}});
    }
    if (!proposed) {
      if (composerAdventureId === payload.adventure_id && actionInput.value.trim() === action) {
        actionInput.value = '';
      } else if (actionDrafts.get(payload.adventure_id)?.trim() === action) {
        actionDrafts.delete(payload.adventure_id);
      }
    }
    if (activeId !== payload.adventure_id) {
      await refresh();
      return;
    }
    const output = document.getElementById('output');
    output.textContent = '';
    if (result.correction) {
      if (drawerRequestId === startingDrawer) showCorrection(result.correction, adventureId);
      return;
    }
    if (result.moves) {
      if (drawerRequestId === startingDrawer) showIronswornMoves(result.moves, result.track_actor, adventureId);
      return;
    }
    if (result.becmi_command_choice) {
      const {title, options, actor, message} = result.becmi_command_choice;
      if (drawerRequestId === startingDrawer) showBecmiChoices(title, options, adventureId, 'becmi-command', actor, message);
      return;
    }
    if (result.progress_marked || result.suggestion_rejected) {
      if (activeId === payload.adventure_id) {
        if (drawerRequestId === startingDrawer && document.body.classList.contains('inventory-open')) closeInventory();
        output.textContent = result.output;
        await refresh();
      }
      return;
    }
    if (result.reroll_choice) {
      showArcherReroll(result, payload.adventure_id);
      void refresh().catch(() => {});
      return;
    }
    if (result.momentum_choice) {
      if (activeId !== payload.adventure_id) return;
      const content = document.createDocumentFragment();
      const summary = document.createElement('p');
      summary.textContent = result.output;
      content.append(summary);
      appendIronswornAction(content, 'Brucia Slancio', `/slancio brucia ${result.momentum_choice}`, result.track_actor, payload.adventure_id);
      appendIronswornAction(content, 'Mantieni il risultato', `/slancio mantieni ${result.momentum_choice}`, result.track_actor, payload.adventure_id);
      openDrawer('Scelta dello Slancio', content);
      return;
    }
    if (result.danger_choice) {
      const {id, options, summary: recap, command, title} = result.danger_choice;
      const content = document.createDocumentFragment();
      const summary = document.createElement('p');
      summary.textContent = recap || result.output;
      content.append(summary);
      for (const {value, label, field} of options) {
        const choice = `${command} ${value} ${id}`;
        if (!field) {
          appendIronswornAction(content, label, choice, result.track_actor, payload.adventure_id);
          continue;
        }
        const details = document.createElement('details');
        const title = document.createElement('summary');
        title.textContent = label;
        const form = document.createElement('form');
        const instruction = document.createElement('label');
        const input = document.createElement('input');
        input.maxLength = 280;
        instruction.append(field, input);
        const confirm = document.createElement('button');
        confirm.textContent = 'Conferma';
        form.append(instruction, confirm);
        form.onsubmit = (event) => {
          event.preventDefault();
          if (activeId !== payload.adventure_id) return;
          const text = input.value.trim().replaceAll("'", "'\\''");
          return sendAction({action: `${choice} '${text}'`, actor: result.track_actor});
        };
        details.append(title, form);
        content.append(details);
      }
      openDrawer(title, content, null, command);
      void refresh().catch(() => {});
      return;
    }
    if ((result.choice_resolved || result.narration_resumed) && drawerRequestId === startingDrawer) closeInventory();
    const returnedChoice = result.adventure?.becmi_choices?.[0]?.id;
    const becmiDrawerResolved = result.adventure && drawerRequestId === startingDrawer &&
      ((activeDrawerCommand === 'becmi-scene' && returnedChoice !== previousBecmiChoice) ||
       (activeDrawerCommand === 'becmi-command' && proposed));
    if (becmiDrawerResolved) closeInventory();
    const refreshedDrawer = drawerRequestId;
    await refresh();
    if (activeId !== payload.adventure_id) return;
    const sheet = result.sheet_actor && result.adventure?.schede_ironsworn?.find(item => item.nome === result.sheet_actor);
    const currentBecmiChoices = state.adventures.find(item => item.id === adventureId)?.becmi_choices;
    if (result.narration_missing) {
      const content = document.createElement('div');
      const status = document.createElement('p');
      status.setAttribute('role', 'status');
      status.textContent = (resuming ? 'Ripresa non riuscita. ' : '') +
        (result.narration_error || 'Il DM non ha terminato la narrazione.') +
        ' L’azione è già salvata. Puoi riprendere senza ripeterla.';
      content.append(status);
      appendIronswornAction(content, 'Riprendi la narrazione', '/riprendi', result.track_actor, adventureId);
      openDrawer('Narrazione interrotta', content, null, '/riprendi');
    } else if (returnedChoice && returnedChoice !== previousBecmiChoice &&
        returnedChoice === currentBecmiChoices?.[0]?.id && !actionActor.disabled &&
        drawerRequestId === refreshedDrawer && (startingDrawer === refreshedDrawer || becmiDrawerResolved)) {
      showBecmiChoices('Come procedi?', currentBecmiChoices, adventureId, 'becmi-scene');
    } else if (result.progress_tracks && activeId === payload.adventure_id) {
      showProgressTracks(result.progress_tracks, result.track_actor, payload.adventure_id, result.track_title);
    } else if (sheet) {
      showIronswornSheet(sheet);
    } else if (result.choice_resolved) {
      output.textContent = result.output.split('\n').at(-1);
    } else if (result.slash === true && result.show_output !== false && typeof result.output === 'string') {
      const command = action.split(/\s+/, 1)[0].toLowerCase();
      openDrawer(`Risultato ${command}`, result.output || 'Nessun contenuto da mostrare.', null,
        ['/riassunto', '/memoria'].includes(command) ? command : null);
    } else if (['/slancio ', '/costopericolo ', '/sceltacombattimento ', '/sceltasoggiorno '].some(command => action.startsWith(command))) {
      closeInventory();
    } else if (typeof result.rule_result === 'string') {
      openDrawer('Esito deterministico /regola', result.rule_result);
    }
  } catch(e) {
    if (activeId === adventureId) {
      document.getElementById('output').textContent = e.message;
      if (resuming && activeDrawerCommand === '/riprendi') {
        document.querySelector('#inventoryContent [role="status"]').textContent = e.message;
      }
      if (e.status === 409 && (resuming || (activeDrawerCommand === 'becmi-scene' && suggestion?.id))) {
        closeInventory();
        await refresh().catch(() => {});
      }
    }
  } finally {
    for (const button of resumeButtons) {
      button.disabled = false;
      button.removeAttribute('aria-busy');
      button.textContent = button.dataset.resumeNarration;
    }
    send.disabled = false;
  }
}

async function initialize() {
  if (sessionChecked || sessionCheckInFlight) return;
  if (pendingLogout) {
    sessionChecked = true;
    showLogin();
    return;
  }
  sessionCheckInFlight = true;
  try {
    const session = await api('/api/session');
    if (typeof session.authenticated !== 'boolean') throw new Error('Risposta di sessione non valida.');
    sessionChecked = true;
    if (session.authenticated) await showGame(session.user);
    else showLogin();
  } catch (error) {
    if (error.status === 401) {
      sessionChecked = true;
      showLogin();
    } else {
      console.error('Verifica della sessione non riuscita:', error);
      document.getElementById('sessionMessage').textContent = 'Servizio temporaneamente non disponibile. Nuovo tentativo in corso…';
    }
  } finally { sessionCheckInFlight = false; }
}

function reportPollingError(error) {
  if (error.status === 401) return;
  console.error('Aggiornamento della sessione non riuscito:', error);
  document.getElementById('refreshError').textContent = `Errore nel caricamento dei dati: ${error.message}`;
}

function activeOnlineAdventure() {
  return state?.adventures.find(item => item.id === activeId && item.joined);
}

async function pollMultiplayer() {
  if (!sessionChecked) {
    await initialize();
    return;
  }
  const multiplayer = state?.adventures.some(a => a.id === activeId && a.joined && a.online_member_count > 1);
  if (state && !multiplayer) return;
  try { await refresh(false, true); }
  catch(e) { reportPollingError(e); }
}

async function heartbeat() {
  try {
    const presence = await updatePresence();
    if (presence && (activeId || stateNeedsRefresh || state?.presence_revision !== presence.presence_revision)) {
      await refresh(false, true);
    }
  }
  catch(e) { reportPollingError(e); }
}

initialize();
window.setInterval(pollMultiplayer, 5000);
window.setInterval(heartbeat, 40000);
window.addEventListener('online', heartbeat);
window.addEventListener('pageshow', event => {
  if (event.persisted) void heartbeat();
});
document.addEventListener('visibilitychange', async () => {
  if (!document.hidden && authenticated) {
    try { await updatePresence(); await refresh(false, true); }
    catch(e) { reportPollingError(e); }
  }
});
