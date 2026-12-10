"""Azioni proposte dal DM, separate dal testo visibile."""

import hashlib
import json
import re
import shlex

from IRONSWORN import ironsworn_avventura, ironsworn_dati, ironsworn_mosse, ironsworn_tracce


_MARKER = re.compile(r"\[AZIONE PROPOSTA:[ \t]*([^\]\r\n]{1,280})\]", re.I)
_LEGACY_MOVE = re.compile(
    r"[, ]*\b(?:digita|usa|scrivi|esegui)\s+`\s*(/mossa[^\r\n`]+)`\s*[.!]?\s*\Z", re.I
)
_MOVE = re.compile(r"/mossa[ \t]+([a-z0-9_/-]+)(?:[ \t]+([a-z]+))?", re.I)
_CONSEGUENZA = re.compile(r"/(danno|stress)[ \t]+([1-5])", re.I)

BECMI_PROMPT = (
    "\nQuando la scena lascia al giocatore una scelta, puoi proporre una sola azione concreta e facoltativa. "
    "Aggiungila su una riga separata come [AZIONE PROPOSTA: Controllo la porta alla ricerca di trappole.]. "
    "Usa un'azione in prima persona, senza comandi e senza determinarne l'esito.\n"
)

IRONSWORN_PROMPT = (
    "\nQuando proponi una prossima mossa, descrivi in italiano cosa potrebbe fare il personaggio. "
    "Aggiungi il comando solo nella riga [AZIONE PROPOSTA: /mossa face_danger iron], adattando mossa e statistica. "
    "Proponi al massimo un comando. Proponi il tiro senza bonus e lascia al giocatore la scelta sullo Slancio.\n"
    "Se il costo narrato è un danno fisico, dichiarane l'entità e proponi [AZIONE PROPOSTA: /danno 2] "
    "adattando il numero al grado della minaccia. Il giocatore deve ancora confermarlo. "
    "Per un costo di stress usa invece [AZIONE PROPOSTA: /stress 2], adattando il numero. "
    "Dopo l'esito di /danno o /stress narra le conseguenze senza proporre di applicare lo stesso costo due volte.\n"
    "Se il giocatore ha già giurato esplicitamente nella cronaca e il giuramento manca dalle TRACCE, "
    "dai priorità alla proposta [AZIONE PROPOSTA: /traccia giuramento pericoloso Recuperare la mappa]. "
    "Adatta grado e titolo al giuramento effettivo e chiedi conferma. Non inventare giuramenti. "
    "Proponi /traccia anche per obiettivi distinti da seguire, come un viaggio o un combattimento. "
    "Se un traguardo significativo fa avanzare una traccia aperta, proponi "
    "[AZIONE PROPOSTA: /segna ID] con l'ID esatto dalle TRACCE e spiega quale risultato hai riconosciuto. "
    "Un indizio decisivo può far avanzare il giuramento esistente: non creare una traccia per l'indizio. "
    "Non proporre due volte il progresso per lo stesso risultato, anche se la proposta precedente è stata rifiutata. "
    "Le proposte richiedono conferma.\n"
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
        conseguenza = _CONSEGUENZA.fullmatch(action)
        if conseguenza:
            comando, punti = conseguenza[1].lower(), conseguenza[2]
            titolo = "Sopporta il Danno" if comando == "danno" else "Sopporta lo Stress"
            return {"action": f"/{comando} {punti}", "label": f"{titolo} ({punti})"}
        match = _MOVE.fullmatch(action)
        if not match:
            return None
        key, stat = match.groups()
        stat = stat.lower() if stat else None
        try:
            key, move = ironsworn_dati.trova_mossa(key)
        except KeyError:
            return None
        if key in (ironsworn_mosse.SOPPORTA_DANNO, ironsworn_mosse.SOPPORTA_STRESS):
            return None
        allowed = {option[option["using"]] for option in ironsworn_dati.opzioni_tiro(move)
                   if option["using"] in ("stat", "condition_meter")}
        if move["roll_type"] != "action_roll" or not allowed or (stat and stat not in allowed):
            return None
        action = f"/mossa {key}" + (f" {stat}" if stat else "")
        return {
            "action": action, "label": ironsworn_dati.nome_mossa(key),
            "stat": stat or (next(iter(allowed)) if len(allowed) == 1 else None),
        }
    if action[0].isalpha() and not any(char in action for char in "/:[]<>"):
        return {"action": action, "label": action}
    return None


def _track_suggestion(action, tracks):
    try:
        parts = shlex.split(action)
    except ValueError:
        return None
    if len(parts) == 2 and parts[0] == "/segna":
        track = next((item for item in tracks if item["id"] == parts[1] and not item["completata"]), None)
        if track:
            return {"action": f'/segna {track["id"]}', "label": f'Segna progresso su «{track["nome"]}»'}
    if len(parts) >= 4 and parts[0] == "/traccia":
        kind = ironsworn_tracce.normalizza_tipo(parts[1])
        if kind not in ironsworn_tracce.TIPI:
            return None
        name = " ".join(parts[3:]).strip()
        if not 1 <= len(name) <= 120 or any(char in name for char in "[]<>"):
            return None
        try:
            rank = ironsworn_tracce.normalizza_rango(parts[2])
        except ValueError:
            return None
        if any(track["tipo"] == kind and track["nome"].casefold() == name.casefold() for track in tracks):
            return None
        label = f'Registra la traccia «{name}» ({ironsworn_tracce.nome_tipo(kind)}, {ironsworn_tracce.RANGHI[rank][0]})'
        return {"action": f"/traccia {kind} {rank} {shlex.quote(name)}", "label": label}
    return None


def latest(adventure, ironsworn):
    story = adventure.get("storia", [])
    if not story or story[-1]["role"] != "model":
        return None
    text = "".join(part.get("text", "") for part in story[-1].get("parts", []))
    _, action = separate(text, ironsworn)
    signature = f"{len(story)}\n{text}"
    suggestion = _validate(action, ironsworn)
    if not suggestion and ironsworn and action:
        tracks = adventure.get("stato_dungeon", {}).get(ironsworn_avventura.CHIAVE_STATO, {}).get("tracce", [])
        suggestion = _track_suggestion(action, tracks)
        if suggestion:
            suggestion["requires_confirmation"] = True
        signature += json.dumps(tracks, sort_keys=True)
    if suggestion:
        suggestion["id"] = hashlib.sha256(signature.encode()).hexdigest()
    return suggestion
