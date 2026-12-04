"""Run Chromium until the page reports that its asynchronous checks finished."""
import errno
import os
import shutil
import signal
import subprocess
import tempfile
import threading
import time

_REPORT = """
<script>
const reportResult = new MutationObserver(() => {
  const result = document.body.dataset.testResult;
  if (!result) return;
  reportResult.disconnect();
  fetch('/__test_result', {method:'POST', body:result});
});
reportResult.observe(document.body, {attributes:true, attributeFilter:['data-test-result']});
</script>
"""


def _stop_browser(process):
    """Stop the dedicated Chromium process tree before removing its profile."""
    if os.name == 'nt':
        if process.poll() is None:
            subprocess.run(
                ['taskkill', '/PID', str(process.pid), '/T', '/F'],
                capture_output=True, timeout=10, check=False,
            )
    else:
        # The group may outlive its leader, so signal it even if poll() is set.
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)
    if os.name != 'nt':
        # SIGTERM can leave renderer/crash-handler children behind.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def _remove_profile(profile, timeout=5):
    """Retry transient file races/locks, but surface persistent cleanup errors."""
    deadline = time.monotonic() + timeout
    while True:
        try:
            shutil.rmtree(profile)
            return
        except FileNotFoundError:
            if not os.path.exists(profile):
                return
            if time.monotonic() >= deadline:
                raise
        except OSError as error:
            if (error.errno not in (errno.ENOTEMPTY, errno.EBUSY, errno.EACCES, errno.EPERM)
                    and getattr(error, 'winerror', None) not in (5, 32, 33, 145)):
                raise
            if time.monotonic() >= deadline:
                raise
        time.sleep(0.1)


def run_browser_scenario(web, web_handler, browser, flags=()):
    completed = threading.Event()
    results = []

    class TestHandler(web.WebHandler):
        def do_POST(self):
            if self.path != '/__test_result':
                return super().do_POST()
            results.append(self.rfile.read(int(self.headers['Content-Length'])).decode('utf-8'))
            try:
                self.send_response(204)
                self.end_headers()
            finally:
                completed.set()

    web_handler.PAGE = web_handler.PAGE.replace('</body>', _REPORT + '</body>')
    with web.ThreadingHTTPServer(('127.0.0.1', 0), TestHandler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            profile = tempfile.mkdtemp()
            try:
                with tempfile.TemporaryFile() as logs:
                    with subprocess.Popen([
                        browser, '--headless', '--disable-gpu', '--no-sandbox',
                        '--no-first-run', '--disable-background-networking',
                        '--user-data-dir=' + profile, *flags,
                        f'http://127.0.0.1:{server.server_port}/',
                    ], stdout=logs, stderr=logs,
                       **({'creationflags': subprocess.CREATE_NEW_PROCESS_GROUP}
                          if os.name == 'nt' else {'start_new_session': True})) as process:
                        deadline = time.monotonic() + 40
                        try:
                            while not completed.wait(0.1):
                                if process.poll() is not None or time.monotonic() >= deadline:
                                    logs.seek(0)
                                    raise AssertionError(
                                        'Chromium non ha comunicato il risultato.\n'
                                        + logs.read().decode('utf-8', errors='replace')[-4000:]
                                    )
                        finally:
                            _stop_browser(process)
            finally:
                _remove_profile(profile)
        finally:
            server.shutdown()
            thread.join()
    assert results == ['PASS'], results
