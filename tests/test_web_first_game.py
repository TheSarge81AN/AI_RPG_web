import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from test_web_engine_switch import browser_path


SCENARIO = r'''
import hashlib
import os
import sys
from web_py import web_main as web
from web_py import web_handler

for username in ('new-player', 'joining-player', 'skip-player'):
    web.AUTH_STORE.add_user(username, 'Player-password-123')
web.game.chiama_gemini = lambda *args, **kwargs: 'La tua avventura inizia.'

original_get = web.WebHandler.do_GET
def expire_session_for_test(self):
    if self.path != '/__test_expire_session':
        return original_get(self)
    token_hash = hashlib.sha256(self.session_token().encode()).hexdigest()
    with web.AUTH_STORE._connect() as conn:
        conn.execute('UPDATE web_sessions SET last_seen_at = 0 WHERE token_hash = ?', (token_hash,))
    web.json_response(self, 200, {'ok': True})
web.WebHandler.do_GET = expire_session_for_test

script = """
(async () => {
  if (window !== window.top) return;
  const check = (condition, message) => { if (!condition) throw new Error(message); };
  const waitFor = async (condition, message) => {
    for (let attempt = 0; attempt < 150; attempt++) {
      if (condition()) return;
      await new Promise(resolve => setTimeout(resolve, 20));
    }
    throw new Error(message);
  };
  async function login(page, name) {
    const result = await page.api('/api/login', {username:name, password:'Player-password-123'});
    await page.showGame(result.user);
  }
  async function createCharacter(doc, name) {
    const el = id => doc.getElementById(id);
    el('firstGameNext').click();
    check(el('characterDialog').open, 'si apre la creazione del personaggio');
    el('cancelChar').click();
    check(!el('firstGameTutorial').hidden && el('newCharBtn').classList.contains('first-game-target'),
      'annullare la scheda lascia il passaggio attivo');
    el('firstGameNext').click();
    el('charName').value = name;
    await el('createChar').closest('form').onsubmit(new Event('submit'));
    await waitFor(() => el('characterList').textContent.includes(name), 'personaggio salvato');
    check(el('adventuresPanel').classList.contains('first-game-target'), 'passaggio alle avventure');
  }
  try {
    const el = id => document.getElementById(id);
    await login(window, 'new-player');
    check(!el('firstGameTutorial').hidden && el('rulesBtn').classList.contains('first-game-target'), 'guida evidenziata');
    el('firstGameLater').click();
    check(el('firstGameTutorial').hidden, 'chiusura temporanea');
    showLogin();
    await login(window, 'new-player');
    check(!el('firstGameTutorial').hidden, 'tutorial riproposto prima della prima partita');
    el('rulesBtn').click();
    check(!el('rulesView').hidden, 'il pulsante indicato apre la guida');
    await el('rulesBack').onclick();
    check(el('engineSwitch').classList.contains('first-game-target') && !mobileSidebar.matches, 'su desktop si passa al modulo');
    document.querySelector('input[value="ironsworn"][name="engineMode"]').click();
    check(el('newCharBtn').classList.contains('first-game-target'), 'Ironsworn selezionabile dal tutorial');
    document.querySelector('input[value="dnd"][name="engineMode"]').click();
    await createCharacter(document, 'Alba');
    check(el('firstGameInstruction').textContent.includes('«Comandi»'), 'istruzioni sui comandi desktop');
    el('commandsBtn').click();
    check(el('inventoryTitle').textContent === 'Comandi disponibili', 'il pulsante indicato apre i comandi');
    el('inventoryClose').click();
    el('firstGameNext').click();
    check(el('adventureDialog').open && !el('firstGameTutorial').hidden, 'aprire la finestra non completa il tutorial');
    el('advTitle').value = 'La prima avventura';
    el('advParty').options[0].selected = true;
    await el('createAdv').onclick(new Event('click'));
    check(el('firstGameTutorial').hidden, 'tutorial concluso alla creazione');
    const created = await api('/api/state');
    check(created.user.first_adventure_started, 'prima partita registrata sull’account');
    const adventure = created.adventures.find(item => item.titolo === 'La prima avventura');
    check(adventure, 'avventura creata');

    const frame = document.createElement('iframe');
    frame.style.cssText = 'position:fixed;left:0;top:0;width:320px;height:640px;border:0';
    const loaded = new Promise(resolve => { frame.onload = resolve; });
    frame.src = '/';
    document.body.append(frame);
    await loaded;
    const page = frame.contentWindow;
    const doc = frame.contentDocument;
    const mobile = id => doc.getElementById(id);
    await waitFor(() => !mobile('gameView').hidden && !mobile('newBtn').disabled, 'pagina mobile pronta');
    check(mobile('firstGameTutorial').hidden, 'account con partita esistente senza tutorial su mobile');
    page.showLogin();
    await login(page, 'joining-player');
    mobile('firstGameNext').click();
    check(mobile('sidebarToggle').classList.contains('first-game-target') &&
      mobile('sidebarToggle').getAttribute('aria-expanded') === 'false', 'passaggio menu solo su mobile');
    mobile('sidebarToggle').click();
    check(mobile('engineSwitch').classList.contains('first-game-target') &&
      mobile('sidebarToggle').getAttribute('aria-expanded') === 'true', 'apertura menu reale');
    const tutorial = mobile('firstGameTutorial').getBoundingClientRect();
    check(tutorial.right <= 320 && mobile('sidebar').getBoundingClientRect().top >= tutorial.bottom,
      'tutorial e menu mobile visibili senza sovrapposizioni');
    mobile('firstGameNext').click();
    await createCharacter(doc, 'Brina');
    check(mobile('firstGameInstruction').textContent.includes('«Com.»'), 'istruzioni sui comandi mobile');
    doc.querySelector('.adv[data-id="' + adventure.id + '"]').click();
    check(mobile('joinDialog').open && !mobile('firstGameTutorial').hidden, 'apertura dialogo di partecipazione');
    await mobile('joinSubmit').onclick(new Event('click'));
    check(mobile('firstGameTutorial').hidden && (await page.api('/api/state')).user.first_adventure_started,
      'tutorial concluso dopo essersi uniti alla sessione');
    frame.remove();

    showLogin();
    await login(window, 'skip-player');
    check(!el('firstGameTutorial').hidden, 'preferenza indipendente per account');
    el('firstGameSkip').click();
    await waitFor(() => el('firstGameTutorial').hidden, 'checkbox registrata');
    showLogin();
    await login(window, 'skip-player');
    const skipped = (await api('/api/state')).user;
    check(skipped.first_game_tutorial_hidden && !skipped.first_adventure_started && el('firstGameTutorial').hidden,
      'preferenza persistente anche prima di giocare');
    el('rulesBtn').click();
    el('creditsBtn').click();
    check(el('creditsDialog').open, 'dialogo aperto alla scadenza');
    await api('/__test_expire_session');
    await heartbeat();
    check(!el('loginForm').hidden && el('rulesView').hidden && !el('creditsDialog').open,
      'la sessione scaduta riporta al login e chiude i dialoghi');
    check(el('loginMessage').textContent.includes('sessione è scaduta'), 'messaggio di sessione scaduta');
    const restored = await api('/api/session');
    check(!restored.authenticated, 'la stessa sessione è scaduta anche alla riapertura');
    const reopened = document.createElement('iframe');
    reopened.src = '/';
    document.body.append(reopened);
    await waitFor(() => reopened.contentDocument?.getElementById('loginForm')?.hidden === false,
      'pagina riaperta con il login visibile');
    check(reopened.contentDocument.getElementById('gameView').hidden, 'nessun ripristino della partita scaduta');
    reopened.remove();
    await login(window, 'skip-player');
    await el('logoutBtn').onclick();
    check(!el('loginForm').hidden && !(await api('/api/session')).authenticated, 'disconnessione esplicita');
    document.body.dataset.testResult = 'PASS';
  } catch (error) {
    document.body.dataset.testResult = 'FAIL: ' + error.message;
  }
})();
"""
web_handler.PAGE = web_handler.PAGE.replace(' defer></script>', '></script>')
web_handler.PAGE = web_handler.PAGE.replace('</body>', '<script>' + script + '</script></body>')
sys.path.insert(0, 'tests')
from web_browser_test_helper import run_browser_scenario
try:
    run_browser_scenario(web, web_handler, os.environ['TEST_BROWSER'], ['--window-size=1280,800'])
finally:
    web.DB.chiudi()
'''


class TestWebFirstGame(unittest.TestCase):
    def test_tutorial_until_create_join_or_opt_out(self):
        browser = browser_path()
        if not browser:
            self.skipTest('Browser Chromium non disponibile')
        with tempfile.TemporaryDirectory() as directory:
            env = os.environ.copy()
            env.pop('RENDER', None)
            env.pop('RENDER_SERVICE_ID', None)
            env.update(DND_DATA_DIR=directory, DB_LOCATION='local', WEB_USERNAME='owner',
                       DnD_USER_PASSWORD='Owner-password-123', GEMINI_API_KEY='fake-for-test', TEST_BROWSER=browser)
            result = subprocess.run([sys.executable, '-B', '-c', SCENARIO], cwd=Path(__file__).resolve().parents[1],
                                    env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
