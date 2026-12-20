"""Azioni proposte dal DM, separate dal testo visibile."""

import hashlib
import json
import re
import shlex

from ASIA import decisioni
from IRONSWORN import ironsworn_avventura, ironsworn_dati, ironsworn_mosse, ironsworn_tracce
from rpg_core import CONFERMA_RIASSUNTO


_MARKER = re.compile(r"\[AZIONE PROPOSTA:[ \t]*([^\]\r\n]{1,280})\]", re.I)
_BECMI_CHOICE = re.compile(r"\[SCELTA GIOCATORE:[ \t]*([^\]\r\n]*)\]", re.I)
_BECMI_DICE_CALL = re.compile(r"\[CHIAMATA DADO\s*:", re.I)
_LEGACY_TRACK_ROW = re.compile(
    r"(?m)^(Traccia creata: |Progresso registrato: |Giuramento di ferro: |Giuramento rinnovato: )?"
    r"[0-9a-f]{8} · (?=(?:voto|giuramento|viaggio|combattimento|legame|altro) · [^\r\n]+"
    r" \((?:Problematico|Preoccupante|Pericoloso|Formidabile|Spaventoso|Estremo|Epico)\) "
    r"(?:10|[0-9])/10(?: \[completata\])?$)"
)
_LEGACY_MOVE = re.compile(
    r"[, ]*\b(?:digita|usa|scrivi|esegui)\s+`\s*(/mossa[^\r\n`]+)`\s*[.!]?\s*\Z", re.I
)
_MOVE = re.compile(r"/mossa[ \t]+([a-z0-9_/-]+)(?:[ \t]+([a-z]+))?", re.I)
_CONSEGUENZA = re.compile(r"/(danno|stress)[ \t]+([1-5])", re.I)

BECMI_PROMPT = (
    "\nSCELTE DEL GIOCATORE BECMI. Risolvi l'azione già dichiarata e descrivine l'esito. "
    "Fermati alla prossima decisione significativa che spetta ai PG. In combattimento chiedi le dichiarazioni "
    "pertinenti al round prima dell'iniziativa, per esempio ritirata o intenzione di lanciare un incantesimo. "
    "Presenta le decisioni emerse dall'incontro, dal morale o dalla reazione dopo aver descritto ciò che i PG "
    "percepiscono. Per esplorazione, trappole, trattative e bivi del modulo, usa solo informazioni note al gruppo. "
    "Se ci sono alternative concrete, aggiungi da due a quattro righe, ciascuna nel formato "
    "[SCELTA GIOCATORE: Controllo la porta alla ricerca di trappole.]. Usa l'italiano, la prima persona, "
    "alternative distinte e senza comandi, una per riga. Non decidere per i PG, non tirare e non applicare le "
    "conseguenze di una scelta appena proposta. Il giocatore può anche dichiarare un'azione diversa. "
    "Per un effettivo lancio di incantesimo rimanda a /lancia, perché il motore deve verificare gli slot. "
    "Se è richiesto solo un tiro o l'esito è obbligatorio, non creare un menu fittizio.\n"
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
    "Solo il motore registra le tracce. Non scrivere «Traccia creata» nella narrazione. "
    "Nella narrazione cita le tracce per nome. Usa gli identificativi soltanto nelle righe di proposta. "
    "Proponi /traccia anche per obiettivi distinti da seguire, come un combattimento. "
    "Non proporre /traccia né /segna per i viaggi: dopo la mossa Intraprendi un Viaggio il motore tira il rango, "
    "crea la traccia e segna le tappe. "
    "Se un traguardo significativo fa avanzare una traccia aperta, proponi "
    "[AZIONE PROPOSTA: /segna ID] con l'ID esatto dalle TRACCE e spiega quale risultato hai riconosciuto. "
    "Un indizio decisivo può far avanzare il giuramento esistente: non creare una traccia per l'indizio. "
    "Non proporre due volte il progresso per lo stesso risultato, anche se la proposta precedente è stata rifiutata. "
    "Le proposte richiedono conferma.\n"
)


def separate(text, ironsworn):
    markers = _MARKER.findall(text)
    visible = _BECMI_CHOICE.sub("", _MARKER.sub("", text)).strip()
    legacy = _LEGACY_MOVE.search(visible) if ironsworn else None
    if legacy:
        visible = visible[:legacy.start()].rstrip()
        if visible and not visible.endswith((".", "!", "?")):
            visible += "."
    if len(markers) > 1:
        return visible, None
    action = markers[0].strip() if markers else legacy[1].strip() if legacy else ""
    return visible, action


def testo_cronaca(role, text, is_ironsworn, tracks=()):
    if role == "model":
        text, _ = separate(text, is_ironsworn)
    if not is_ironsworn or (role == "user" and "\n[ESITO DEL MOTORE]\n" not in text):
        return text
    if role == "user":
        text = re.sub(r"^(\[[^\]\n]+\] )(/[^\n]+)", lambda match: (
            match[1] + ironsworn_tracce.descrivi_azione(match[2], tracks)
        ), text, count=1)
    text = _LEGACY_TRACK_ROW.sub(lambda match: match[1] or "Progresso registrato: ", text)
    text = re.sub(r"(?m)^(Traccia creata: |Progresso registrato: )voto(?= · )", r"\1giuramento", text)
    for track in tracks:
        original_name = track["nome"]
        name = ironsworn_tracce.normalizza_nome(original_name)
        if original_name != name:
            text = text.replace(original_name, name)
        text = text.replace(f"{name} /segna {name}", name)
        ids = [track["id"], track.get("evento_completamento")]
        for track_id in filter(None, ids):
            text = re.sub(rf"\b{re.escape(track_id)}\b", lambda _match: name, text)
    return text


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
        if track and track["tipo"] != "viaggio":
            return {"action": f'/segna {track["id"]}', "label": f'Segna progresso su «{track["nome"]}»'}
    if len(parts) >= 4 and parts[0] == "/traccia":
        kind = ironsworn_tracce.normalizza_tipo(parts[1])
        if kind not in ironsworn_tracce.TIPI or kind == "viaggio":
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
    if ironsworn:
        state = adventure.get("stato_dungeon", {})
        decision = state.get("ironsworn", {}).get("decisione_asia", {})
        if decision.get("riga") == len(story):
            actor = decision["attore"]
            track = next((t for t in decisioni.candidati(state, actor)
                          if t["id"] == decision["id"] and t["tacche"] == decision["tacche"]), None)
            if track and ironsworn_tracce.caselle_piene(track) >= 7:
                label, more, continuation = decisioni.AZIONI[track["tipo"]]
                signature += json.dumps([adventure.get("id"), decision, track], sort_keys=True)
                token = hashlib.sha256(signature.encode()).hexdigest()
                return {"id": token, "actor": actor, "action": "/completa " + track["id"], "label": label,
                        "track": track["nome"], "progress": ironsworn_tracce.caselle_piene(track),
                        "alternative": {"id": token, "actor": actor, "action": continuation, "label": more}}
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


def becmi_choices(adventure):
    story = adventure.get("storia", [])
    for index in range(len(story) - 1, -1, -1):
        message = story[index]
        text = "".join(part.get("text", "") for part in message.get("parts", []))
        if message["role"] == "user":
            if text.startswith("[Domanda al DM - "):
                continue
            return []
        if text == CONFERMA_RIASSUNTO:
            continue
        if index > 0 and story[index - 1]["role"] == "user":
            previous = story[index - 1].get("parts", [])
            if any(part.get("text", "").startswith("[Domanda al DM - ") for part in previous):
                continue
        if _BECMI_DICE_CALL.search(text):
            return []
        options = {}
        for raw in _BECMI_CHOICE.findall(text):
            action = raw.strip()
            suggestion = _validate(action, False) if len(action) <= 280 else None
            if suggestion:
                options.setdefault(action.casefold().rstrip(".!?"), suggestion)
        if not 2 <= len(options) <= 4:
            return []
        for option in options.values():
            signature = f"{adventure['id']}\n{index}\n{text}\n{option['action']}"
            option["id"] = hashlib.sha256(signature.encode()).hexdigest()
        return list(options.values())
    return []
