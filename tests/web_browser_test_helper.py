"""Run Chromium until the page reports that its asynchronous checks finished."""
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
            with tempfile.TemporaryDirectory() as profile, tempfile.TemporaryFile() as logs:
                with subprocess.Popen([
                    browser, '--headless', '--disable-gpu', '--no-sandbox',
                    '--no-first-run', '--disable-background-networking',
                    '--user-data-dir=' + profile, *flags,
                    f'http://127.0.0.1:{server.server_port}/',
                ], stdout=logs, stderr=logs) as process:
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
                        if process.poll() is None:
                            process.terminate()
                        process.wait(timeout=10)
        finally:
            server.shutdown()
            thread.join()
    assert results == ['PASS'], results
