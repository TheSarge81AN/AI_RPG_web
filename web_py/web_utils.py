"""Utility condivise del backend web D&D."""
import io
import json
import re
from contextlib import redirect_stdout
from web_py import web_sicurezza

def strip_ansi_codes(value):
    if isinstance(value, str):
        return re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", value)
    if isinstance(value, dict):
        return {strip_ansi_codes(key): strip_ansi_codes(item) for key, item in value.items()}
    if isinstance(value, list):
        return [strip_ansi_codes(item) for item in value]
    if isinstance(value, tuple):
        return tuple(strip_ansi_codes(item) for item in value)
    return value


def json_response(handler, status, data, headers=None):
    payload = json.dumps(strip_ansi_codes(data), ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(payload)))
    handler.send_header("Cache-Control", "no-store")
    for name, value in {**web_sicurezza.intestazioni_sicurezza(), **(headers or {})}.items():
        handler.send_header(name, value)
    handler.end_headers()
    handler.wfile.write(payload)


def body_json(handler, max_bytes=web_sicurezza.MAX_BODY_BYTES):
    size = int(handler.headers.get("Content-Length", "0"))
    web_sicurezza.valida_dimensione_body(size, max_bytes)
    if not size:
        return {}
    return json.loads(handler.rfile.read(size).decode("utf-8"))


def capture_console(callback):
    output = io.StringIO()
    with redirect_stdout(output):
        result = callback()
    text = output.getvalue().strip()
    return text, result
