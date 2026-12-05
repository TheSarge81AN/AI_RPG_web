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

script = """
(async () => {
  if (window !== window.top) return;
  const check = (condition, message) => { if (!condition) throw new Error(message); };
  try {
	await new Promise(resolve => setTimeout(resolve, 300));
	const donationBox = document.getElementById('loginSponsorship');
	await loadLoginSponsorship();
	check(!donationBox.hidden && donationBox.getBoundingClientRect().top >=
	  document.getElementById('loginForm').getBoundingClientRect().bottom, 'donazioni sotto le credenziali');
	check(donationBox.getBoundingClientRect().right <= document.documentElement.clientWidth, 'box donazioni nel viewport');
	const login = await api('/api/login', {username:'owner', password:'Owner-password-123'});
	await showGame(login.user);
	await openAdmin();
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
	  frame.remove();
	}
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
		for size in ('1445,768', '900,720', '700,720', '500,720'):
			with self.subTest(size=size), tempfile.TemporaryDirectory() as directory:
				Path(directory, 'utenti_web.json').write_text('{"users": []}', encoding='utf-8')
				env = os.environ.copy()
				env.pop('RENDER', None)
				env.pop('RENDER_SERVICE_ID', None)
				env.update(DND_DATA_DIR=directory, DB_LOCATION='local', WEB_USERNAME='owner',
						   DnD_USER_PASSWORD='Owner-password-123', TEST_BROWSER=browser, TEST_WINDOW=size)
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

