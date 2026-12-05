"""Configurazione pubblica della donazione PayPal."""
import base64
import binascii
import json
import re
from pathlib import Path

MAX_QR_BYTES = 256 * 1024
MAX_BODY_BYTES = 4 * ((MAX_QR_BYTES + 2) // 3) + 2048
PAYPAL_LINK = re.compile(
    r"https://(?:www\.)?paypal\.me/[A-Za-z0-9][A-Za-z0-9_.-]{0,63}(?:/\d+(?:\.\d{1,2})?(?:[A-Za-z]{3})?)?/?",
    re.IGNORECASE,
)
QR_FORMAT = re.compile(r"data:(image/(?:png|jpeg|webp));base64,([A-Za-z0-9+/=]+)")


def validate_qr(value):
    match = QR_FORMAT.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise ValueError("Carica un'immagine PNG, JPEG o WebP.")
    mime_type, encoded = match.groups()
    try:
        payload = base64.b64decode(encoded, validate=True)
    except binascii.Error:
        raise ValueError("Immagine QR non valida.") from None
    if len(payload) > MAX_QR_BYTES:
        raise ValueError("Il QR code può occupare al massimo 256 KB.")
    signatures = {
        "image/png": payload.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR"),
        "image/jpeg": payload.startswith(b"\xff\xd8\xff") and payload.endswith(b"\xff\xd9"),
        "image/webp": payload.startswith(b"RIFF") and payload[8:12] == b"WEBP",
    }
    if not signatures[mime_type]:
        raise ValueError("Il contenuto del QR code non corrisponde al formato dell'immagine.")
    return value


class SponsorshipStore:
    def __init__(self, conn, qr_path):
        self.conn = conn
        qr = ""
        if Path(qr_path).is_file():
            qr = "data:image/webp;base64," + base64.b64encode(Path(qr_path).read_bytes()).decode("ascii")
        self.default = {"enabled": True, "url": "https://paypal.me/Emanuele81an", "qr": qr}
        with conn:
            conn.execute("CREATE TABLE IF NOT EXISTS web_sponsorship (id INTEGER PRIMARY KEY, settings TEXT NOT NULL)")

    def get(self):
        row = self.conn.execute("SELECT settings FROM web_sponsorship WHERE id = 1").fetchone()
        return json.loads(row["settings"]) if row else self.default.copy()

    def save(self, data):
        if not isinstance(data, dict):
            raise ValueError("Configurazione donazioni non valida.")
        enabled, url = data.get("enabled"), data.get("url")
        if type(enabled) is not bool or not isinstance(url, str):
            raise ValueError("Configurazione donazioni non valida.")
        url = url.strip()
        if (enabled or url) and not PAYPAL_LINK.fullmatch(url):
            raise ValueError("Inserisci un link HTTPS PayPal.Me valido.")
        current = self.get()
        qr = current["qr"]
        if "qr" in data:
            qr = "" if data["qr"] == "" else validate_qr(data["qr"])
        elif url.rstrip("/").lower() != current["url"].rstrip("/").lower():
            qr = ""
        settings = {"enabled": enabled, "url": url, "qr": qr}
        with self.conn:
            self.conn.execute(
                "INSERT INTO web_sponsorship (id, settings) VALUES (1, ?) "
                "ON CONFLICT(id) DO UPDATE SET settings = excluded.settings",
                (json.dumps(settings),),
            )
        return settings
