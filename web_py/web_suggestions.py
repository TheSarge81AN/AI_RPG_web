"""Azioni proposte dal DM, separate dal testo visibile."""

import hashlib
import re

from IRONSWORN import ironsworn_dati


_MARKER = re.compile(r"\[AZIONE PROPOSTA:[ \t]*([^\]\r\n]{1,280})\]", re.I)
_LEGACY_MOVE = re.compile(
    r"[, ]*\b(?:digita|usa|scrivi|esegui)\s+`\s*(/mossa[^\r\n`]+)`\s*[.!]?\s*\Z", re.I
)
_MOVE = re.compile(r"/mossa[ \t]+([a-z0-9_/-]+)(?:[ \t]+([a-z]+))?", re.I)

BECMI_PROMPT = (
    "\nQuando la scena lascia al giocatore una scelta, puoi proporre una sola azione concreta e facoltativa. "
    "Aggiungila su una riga separata come [AZIONE PROPOSTA: Controllo la porta alla ricerca di trappole.]. "
    "Usa un'azione in prima persona, senza comandi e senza determinarne l'esito.\n"
)

IRONSWORN_PROMPT = (
    "\nQuando proponi una prossima mossa, descrivi in italiano cosa potrebbe fare il personaggio. "
    "Aggiungi il comando solo nella riga [AZIONE PROPOSTA: /mossa face_danger iron], adattando mossa e statistica. "
    "Proponi al massimo una mossa. Evita bonus e consumo di slancio.\n"
)


def separate(text, ironsworn):
    markers = _MARKER.findall(text)
    visible = _MARKER.sub("", text).strip()
    legacy = _LEGACY_MOVE.search(visible) if ironsworn else None
    if legacy:
        visible = visible[:legacy.start()].rstrip()
        if visible and not visible.endswith((".", "!", "?")):
            visible += "."
    if len(markers) > 1:
        return visible, None
    action = markers[0].strip() if markers else legacy[1].strip() if legacy else ""
    return visible, action


def _validate(action, ironsworn):
    if not action:
        return None
    if ironsworn:
        match = _MOVE.fullmatch(action)
        if not match:
            return None
        key, stat = match.groups()
        stat = stat.lower() if stat else None
        try:
            key, move = ironsworn_dati.trova_mossa(key)
        except KeyError:
            return None
        allowed = {option[option["using"]] for option in ironsworn_dati.opzioni_tiro(move)
                   if option["using"] in ("stat", "condition_meter")}
        if move["roll_type"] != "action_roll" or not allowed or (stat and stat not in allowed):
            return None
        action = f"/mossa {key}" + (f" {stat}" if stat else "")
        return {
            "action": action, "label": move["name"],
            "stat": stat or (next(iter(allowed)) if len(allowed) == 1 else None),
        }
    if action[0].isalpha() and not any(char in action for char in "/:[]<>"):
        return {"action": action, "label": action}
    return None


def latest(adventure, ironsworn):
    story = adventure.get("storia", [])
    if not story or story[-1]["role"] != "model":
        return None
    text = "".join(part.get("text", "") for part in story[-1].get("parts", []))
    _, action = separate(text, ironsworn)
    suggestion = _validate(action, ironsworn)
    if suggestion:
        suggestion["id"] = hashlib.sha256(f"{len(story)}\n{text}".encode()).hexdigest()
    return suggestion
