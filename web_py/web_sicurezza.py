"""Utilità di sicurezza e robustezza per il server web.

Questo modulo centralizza le protezioni lato web senza modificare il motore
di gioco: sanificazione del marker riservato, limite del corpo delle
richieste e intestazioni di sicurezza.
"""

import re

MAX_BODY_BYTES = 64 * 1024
MOTORE_MARKER = re.compile(r"\[\s*ESITO\s+DEL\s+MOTORE\s*\]", re.IGNORECASE)


def pulisci_azione_utente(action: str) -> str:
    """Rimuove il marker riservato dall'input dell'utente."""
    if not isinstance(action, str):
        return ""
    return MOTORE_MARKER.sub("", action).strip()


def proteggi_esito_motore(output: str) -> str:
    """Impedisce che l'output del motore possa essere confuso con input utente."""
    if not isinstance(output, str):
        return ""
    return output.replace("[ESITO DEL MOTORE]", "[TESTO UTENTE BLOCCATO]")


def valida_dimensione_body(size: int, max_bytes: int = MAX_BODY_BYTES) -> None:
    """Solleva ValueError se il corpo supera il limite consentito."""
    if not 0 <= size <= max_bytes:
        raise ValueError("Corpo della richiesta troppo grande.")


def intestazioni_sicurezza() -> dict:
    """Restituisce le intestazioni di sicurezza da applicare alle risposte."""
    return {
        "X-Frame-Options": "DENY",
        "Content-Security-Policy": (
            "default-src 'self'; img-src 'self' data:; "
            "style-src 'self' 'unsafe-inline'; script-src 'self'"
        ),
    }
