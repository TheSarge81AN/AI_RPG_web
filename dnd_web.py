import getpass
import io
import json
import os
import re
import shlex
import shutil
import sqlite3
import sys
import tempfile
import threading
import uuid
import webbrowser
import zipfile
from contextlib import ExitStack, redirect_stdout
from datetime import datetime
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote as url_quote, urlsplit

import db_backend
import dnd_fork as game
from IRONSWORN import ironsworn_db
from IRONSWORN import ironsworn_avventura
from IRONSWORN import ironsworn_dati
from IRONSWORN import ironsworn_fork
from IRONSWORN import ironsworn_personaggio
from BECMI import regole_aggiuntive
from BECMI import regole_sessione
from BECMI import ricompense_web
import web_sicurezza
import web_auth


ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)
IS_RENDER = bool(os.environ.get("RENDER") or os.environ.get("RENDER_SERVICE_ID"))
DB_LOCATION = os.environ.get("DB_LOCATION", "local").strip()
DATABASE_IS_REMOTE = DB_LOCATION.casefold() != "local"
if DATABASE_IS_REMOTE and not db_backend.is_remote(DB_LOCATION):
    raise ValueError("DB_LOCATION deve essere 'local' oppure una connection string PostgreSQL (postgres:// o postgresql://).")
DATA_DIR_ENV = os.environ.get("DND_DATA_DIR", "").strip()
if IS_RENDER and not DATABASE_IS_REMOTE and not DATA_DIR_ENV:
    raise RuntimeError("DND_DATA_DIR non configurata. Su Render impostala sul mount path del disco persistente (/var/data).")
DATA_DIR = os.path.abspath(DATA_DIR_ENV or ROOT)
os.makedirs(DATA_DIR, exist_ok=True)


def migrate_persistent_data(filename, sqlite_database=False):
    source_path = os.path.join(ROOT, filename)
    target_path = os.path.join(DATA_DIR, filename)
    if os.path.abspath(source_path) == os.path.abspath(target_path) or os.path.exists(target_path) or not os.path.isfile(source_path):
        return
    if sqlite_database:
        temporary_path = None
        try:
            with tempfile.NamedTemporaryFile(prefix=".migration-", suffix=".db", dir=DATA_DIR, delete=False) as temporary_file:
                temporary_path = temporary_file.name
            source = sqlite3.connect(source_path)
            target = sqlite3.connect(temporary_path)
            try:
                source.backup(target)
            finally:
                target.close()
                source.close()
            os.replace(temporary_path, target_path)
        except Exception:
            if temporary_path and os.path.exists(temporary_path):
                os.remove(temporary_path)
            raise
    else:
        shutil.copy2(source_path, target_path)


DB_FILENAME = os.path.basename(game.DB_FILE)
KEY_FILENAME = os.path.basename(game.KEY_FILE)
migrate_persistent_data("utenti_web.json")
migrate_persistent_data(KEY_FILENAME)
if DATABASE_IS_REMOTE:
    game.DB_FILE = DB_LOCATION
    game.KEY_FILE = os.path.join(DATA_DIR, KEY_FILENAME)
else:
    migrate_persistent_data(DB_FILENAME, sqlite_database=True)
    game.DB_FILE = os.path.join(DATA_DIR, DB_FILENAME)
    game.KEY_FILE = os.path.join(DATA_DIR, KEY_FILENAME)
HOST = os.environ.get("HOST", "0.0.0.0" if IS_RENDER else "127.0.0.1")
PORT = int(os.environ.get("PORT", "8765"))
WEB_USERNAME = os.environ.get("WEB_USERNAME", "")
WEB_PASSWORD = os.environ.get("DnD_USER_PASSWORD", "")
USERS_FILE = os.path.join(DATA_DIR, "utenti_web.json")
DB = game.DnDDatabase(game.DB_FILE)
IRONSWORN_DB = ironsworn_db.IronswornDatabase(DB.conn)
AUTH_STORE = web_auth.WebAuthStore(game.DB_FILE, USERS_FILE, WEB_USERNAME, WEB_PASSWORD)
LOCK = threading.Lock()
ADVENTURE_LOCKS_LOCK = threading.Lock()
ADVENTURE_LOCKS = {}
RAZZE_PERSONAGGIO = ("Umano", "Elfo", "Nano", "Halfling")
RAZZA_PER_CLASSE_BECMI = {"2": "Elfo", "3": "Nano", "7": "Halfling"}
game.migra_json_in_sqlite(DB)


def api_key_active():
    key = getattr(game, "API_KEY_ATTIVA", "")
    if key:
        return key
    return game.carica_api_key_salvata() or os.environ.get("GEMINI_API_KEY", "").strip()


def api_key_status():
    saved_key = game.carica_api_key_salvata()
    environment_key = os.environ.get("GEMINI_API_KEY", "").strip()
    active_key = api_key_active()
    if active_key and active_key == saved_key:
        source = "file"
    elif active_key and active_key == environment_key:
        source = "variabile d'ambiente"
    elif active_key:
        source = "argomento o pannello admin"
    else:
        source = "non configurata"
    masked = f"{active_key[:4]}…{active_key[-4:]}" if len(active_key) > 8 else "****" if active_key else ""
    return {"configured": bool(active_key), "source": source, "masked": masked}


def scanned_module_path(adventure):
    path = adventure.get('modulo_pdf', '')
    if not adventure.get('modulo_testo') and path and os.path.isabs(path):
        if not os.path.isfile(path):
            raise FileNotFoundError("Il modulo PDF scansionato non è più disponibile sul server.")
        return path
    return None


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


def adventure_lock_for(adventure_id):
    with ADVENTURE_LOCKS_LOCK:
        return ADVENTURE_LOCKS.setdefault(adventure_id, threading.Lock())


def body_json(handler):
    size = int(handler.headers.get("Content-Length", "0"))
    web_sicurezza.valida_dimensione_body(size)
    if not size:
        return {}
    return json.loads(handler.rfile.read(size).decode("utf-8"))


def safe_adventures():
    return DB.carica_tutte_avventure()


def safe_characters():
    return DB.carica_tutti_personaggi()


def character_view(character):
    return {
        "nome": character["nome"],
        "classe": character["classe"],
        "razza": character.get("razza", "Umano"),
        "livello": character["livello"],
        "allineamento": character["allineamento"],
        "deceduto": bool(character.get("deceduto", False)),
        "avventura_morte": character.get("avventura_morte", ""),
        "pf_attuali": character["pf_attuali"],
        "pf_max": character["pf_max"],
        "ca": character["ca"],
        "mo": character["mo"],
        "pe": character["pe"],
        "livello_disponibile": game.livello_disponibile(character),
    }


EDITABLE_CHARACTER_FIELDS = (
    "livello", "allineamento", "forza", "intelligenza", "saggezza", "destrezza",
    "costituzione", "carisma", "pf_attuali", "pf_max", "ca", "mo", "pe",
    "deceduto", "equip", "incantesimi_appresi", "incantesimi_memorizzati", "slot_usati",
)


def ironsworn_character_view(pg):
    return {
        "nome": pg["nome"],
        "origine": ironsworn_personaggio.ORIGINI.get(pg.get("origine"), pg.get("origine", "")),
        "statistiche": pg["statistiche"],
        "indicatori": pg["indicatori"],
        "slancio": pg["slancio"],
        "asset": [ironsworn_dati.get_asset(a["id"])["name"] for a in pg["asset"]],
        "riepilogo": ironsworn_personaggio.riepilogo(pg),
    }


def adventure_engine(adventure):
    return adventure.get("stato_dungeon", {}).get("motore", ironsworn_fork.MOTORE_DND)


def ironsworn_party(adventure):
    names = adventure.get("party") or [adventure.get("eroe", "")]
    return [pg for pg in (IRONSWORN_DB.carica(name) for name in names) if pg]


def ironsworn_options():
    return {
        "statistiche": [
            {"key": key, "nome": ironsworn_personaggio.NOMI_STAT[key]} for key in ironsworn_dati.STATISTICHE
        ],
        "valori": list(ironsworn_personaggio.ARRAY_STATISTICHE),
        "num_asset": ironsworn_personaggio.NUM_ASSET_INIZIALI,
        "asset": [
            {"id": key, "nome": asset["name"], "categoria": asset["category"]}
            for key, asset in ironsworn_dati.elenca_asset().items()
        ],
        "origini": [{"key": k, "nome": v} for k, v in ironsworn_personaggio.ORIGINI.items()],
    }


def editable_character_view(hero):
    return {field: hero[field] for field in EDITABLE_CHARACTER_FIELDS}


def validate_character_edit(hero, changes, adventure):
    if not isinstance(changes, dict) or not changes or set(changes) - set(EDITABLE_CHARACTER_FIELDS):
        raise ValueError("Seleziona almeno un campo modificabile valido.")
    result = dict(hero)
    limits = {
        "livello": (1, 36 if hero.get("immortale") else game.trova_dati_classe(hero["classe"])["max_liv"]),
        "pf_attuali": (0, 1000000), "pf_max": (1, 1000000), "ca": (-100, 100),
        "mo": (0, 1000000000), "pe": (0, 1000000000),
        **{field: (1, 100) for field in ("forza", "intelligenza", "saggezza", "destrezza", "costituzione", "carisma")},
    }
    for field, value in changes.items():
        if field in limits:
            low, high = limits[field]
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f"Valore non valido per {field}: inserisci un intero tra {low} e {high}.")
        elif field == "allineamento":
            if value not in ("Legale", "Neutrale", "Caotico"):
                raise ValueError("Allineamento non valido.")
        elif field == "deceduto":
            if type(value) is not bool:
                raise ValueError("Stato di morte non valido.")
        elif field in ("equip", "incantesimi_appresi", "incantesimi_memorizzati"):
            if (not isinstance(value, list) or len(value) > 200 or
                    any(not isinstance(item, str) or not item.strip() or len(item) > 200 for item in value)):
                raise ValueError(f"Elenco non valido per {field}.")
            value = [item.strip() for item in value]
        elif field == "slot_usati":
            if not isinstance(value, dict) or any(
                not isinstance(key, str) or key not in tuple(str(n) for n in range(1, 10)) or
                type(count) is not int or count < 0 or count > 100 for key, count in value.items()
            ):
                raise ValueError("Slot usati non validi: indica un oggetto JSON con cerchi da 1 a 9 e conteggi interi non negativi.")
        result[field] = value
    if result["pf_attuali"] > result["pf_max"]:
        raise ValueError("I PF attuali non possono superare i PF massimi.")
    if result["deceduto"] and result["pf_attuali"] > 0:
        raise ValueError("Un personaggio deceduto deve avere 0 PF.")
    if not result["deceduto"] and result["pf_attuali"] == 0 and "morte_5e" not in regole_sessione.regole_attive(adventure):
        raise ValueError("Senza tiri salvezza contro morte un personaggio a 0 PF è deceduto.")
    slots = game.slot_incantesimi_per_cerchio(result["classe"], result["livello"], result.get("immortale", False))
    if "slot_usati" in changes or "livello" in changes:
        if any(count > slots.get(int(circle), 0) for circle, count in result["slot_usati"].items()):
            raise ValueError("Gli slot usati superano quelli disponibili per classe e livello.")
    if "incantesimi_appresi" in changes:
        classe = result["classe"].lower()
        tipo_appreso = "arcano" if classe in ("mago", "elfo") else "divino" if classe in ("chierico", "druido", "paladino") else None
        learned = result["incantesimi_appresi"]
        if len(set(learned)) != len(learned):
            raise ValueError("Gli incantesimi appresi non possono contenere duplicati.")
        for spell in learned:
            info = game.INCANTESIMI_DATABASE.get(spell)
            if not info or info["tipo"] != tipo_appreso:
                raise ValueError(f"Incantesimo non valido per la classe: {spell}.")
    if "incantesimi_memorizzati" in changes or "livello" in changes or "incantesimi_appresi" in changes:
        tipo = "arcano" if result["classe"].lower() in ("mago", "elfo") else "divino"
        counts = {}
        for spell in result["incantesimi_memorizzati"]:
            info = game.INCANTESIMI_DATABASE.get(spell)
            if not info or info["tipo"] != tipo or info["cerchio"] not in slots:
                raise ValueError(f"Incantesimo non disponibile per questo personaggio: {spell}.")
            if spell not in result["incantesimi_appresi"]:
                raise ValueError(f"Incantesimo preparato ma non appreso: {spell}. Correggi entrambi gli elenchi.")
            circle = info["cerchio"]
            counts[circle] = counts.get(circle, 0) + 1
            if counts[circle] > slots[circle]:
                raise ValueError(f"Troppi incantesimi preparati per il cerchio {circle}.")
    if result["deceduto"] and not hero.get("deceduto"):
        result["avventura_morte"] = adventure["titolo"]
    elif not result["deceduto"]:
        result["avventura_morte"] = ""
    return result


def adventure_view(adventure, user):
    party = adventure.get("party") or [adventure.get("eroe", "Valen di Corvobianco")]
    storia = adventure.get("storia", [])
    return {
        "id": adventure["id"],
        "titolo": adventure["titolo"],
        "party": party,
        "data": adventure.get("data", ""),
        "modulo_pdf": adventure.get("modulo_pdf", ""),
        "modalita": adventure.get("stato_dungeon", {}).get("modalita_gioco", game.MODALITA_GIOCO),
        "motore": adventure_engine(adventure),
        "motore_info": ironsworn_fork.INFO_MOTORI[adventure_engine(adventure)],
        "schede_ironsworn": [
            {**ironsworn_character_view(pg), "owned_by_current_user": IRONSWORN_DB.proprietario(pg["nome"]) == user["id"]}
            for pg in (ironsworn_party(adventure) if adventure_engine(adventure) == ironsworn_fork.MOTORE_IRONSWORN else [])
        ],
        "regole_aggiuntive": adventure.get("stato_dungeon", {}).get("regole_aggiuntive", []),
        "storia": [
            {
                "role": message["role"],
                "text": "".join(part.get("text", "") for part in message.get("parts", []))
            }
            for message in storia[-200:]
            if message.get("parts")
        ],
    }


def get_party(adventure, characters):
    party_names = adventure.get("party") or [adventure.get("eroe", "Valen di Corvobianco")]
    party = []
    for name in party_names:
        hero = characters.get(name)
        if not hero:
            _, hero = game.normalizza_personaggio_json(name, {})
            DB.salva_personaggio(hero)
            characters = DB.carica_tutti_personaggi()
            hero = characters[name]
        party.append(hero)
    return party


def action_actor_override(action, party_names):
    stripped = action.strip()
    if not stripped:
        return None
    for name in sorted(party_names, key=len, reverse=True):
        if stripped[:len(name)].casefold() != name.casefold():
            continue
        remainder = stripped[len(name):]
        if not remainder or not (remainder[0].isspace() or remainder[0] in ":,-—"):
            continue
        actor_action = remainder.lstrip(" \\t:,-—").strip()
        if actor_action:
            return name, actor_action
    return None


def parse_party_action_lines(action, party_names):
    lines = [line.strip() for line in action.splitlines() if line.strip()]
    if len(lines) < 2:
        return None

    parsed = []
    for line in lines:
        item = action_actor_override(line, party_names)
        if item is None:
            return []
        parsed.append(item)
    return parsed


def is_unverified_spell_cast(action):
    text = action.casefold()
    casting_verb = r"\b(?:lancia|lancio|lanciare|lanciamo|lanciate|cast|casts|casta|castare)\b"
    spell_names = sorted(game.INCANTESIMI_DATABASE, key=len, reverse=True)
    mentions_spell = any(spell.casefold() in text for spell in spell_names)
    mentions_spellcasting = re.search(r"\bincantesim\w*\b", text) is not None
    return (mentions_spell or mentions_spellcasting) and re.search(casting_verb, text) is not None


def resolve_web_spell_cast(action, party, actor_name):
    command, _, spell_query = action.strip().partition(" ")
    if command.casefold() not in ("/lancia", "/cast"):
        return False, "", ""

    actor = next((hero for hero in party if hero["nome"].casefold() == actor_name.casefold()), None)
    if actor is None:
        return True, "Personaggio non trovato nel party.", ""

    available = actor.get("incantesimi_memorizzati", [])
    if not spell_query.strip():
        spells = ", ".join(available) if available else "nessuno"
        return True, f"Sintassi: {actor['nome']}: /lancia <incantesimo>. Preparati disponibili: {spells}.", ""

    query = spell_query.strip().casefold()
    matches = [spell for spell in available if query == spell.casefold()]
    if not matches:
        matches = [spell for spell in available if query in spell.casefold()]
    if len(matches) != 1:
        spells = ", ".join(available) if available else "nessuno"
        message = (
            f"Incantesimo non preparato o non univoco per {actor['nome']}. "
            f"Incantesimi preparati disponibili: {spells}."
        )
        return True, message, ""

    spell = matches[0]
    if spell not in game.incantesimi_disponibili_per_eroe(actor):
        return True, f"L'incantesimo {spell} non è appreso o non è disponibile per questo personaggio; lancio annullato.", ""
    spell_data = game.INCANTESIMI_DATABASE.get(spell)
    if not spell_data:
        return True, f"L'incantesimo {spell} non ha dati validi nel catalogo; lancio annullato.", ""

    slots = game.slot_incantesimi_per_cerchio(
        actor["classe"], actor["livello"], actor.get("immortale", False)
    )
    circle = spell_data["cerchio"]
    used = actor.setdefault("slot_usati", {}).get(str(circle), 0)
    total = slots.get(circle, 0)
    if total <= 0 or used >= total:
        return True, f"Nessuno slot disponibile per l'incantesimo {spell}; lancio annullato.", ""

    actor["slot_usati"][str(circle)] = used + 1
    actor["incantesimi_memorizzati"].remove(spell)
    authorized_action = (
        f"[LANCIO INCANTESIMO AUTORIZZATO DAL MOTORE: {actor['nome']} lancia {spell} "
        f"(cerchio {circle}); uno slot consumato. Effetto catalogato: {spell_data['desc']}]"
    )
    return True, "", authorized_action


def capture_console(callback):
    output = io.StringIO()
    with redirect_stdout(output):
        result = callback()
    text = output.getvalue().strip()
    return text, result


def web_export_kind(action):
    command = " ".join(str(action).strip().lower().split())
    if command in ("/help pdf", "/comandi pdf", "/esporta manuale", "/esporta comandi", "/esporta help"):
        return "manual"
    if command in ("/scheda pdf", "/schedapdf"):
        return "character"
    if command in ("/esporta scheda", "/esporta schede", "/esporta schedapdf"):
        return "sheets"
    if command.startswith(("/mappa pdf", "/mappapdf")) or command in ("/esporta mappa", "/esporta mappapdf", "/export mappa"):
        return "map"
    if command == "/salva_cronaca" or command.startswith(("/esporta", "/export")):
        return "chronicle"
    return None


def create_web_export(kind, adventure, party):
    if kind == "manual":
        _, path = capture_console(lambda: game.aggiorna_manuale_comandi_pdf(forza=True, silenzioso=False))
    elif kind == "character":
        _, path = capture_console(lambda: game.esporta_scheda_pdf_a4(party[0]))
    elif kind == "sheets":
        _, path = capture_console(lambda: [game.esporta_scheda_pdf_a4(hero) for hero in party])
    elif kind == "map":
        _, path = capture_console(lambda: game.esporta_mappa_pdf_a4(adventure, party))
    else:
        _, path = capture_console(lambda: game.esporta_cronaca_avventura(DB, adventure, party))

    paths = path if isinstance(path, list) else [path]
    allowed_directories = {
        os.path.realpath(ROOT),
        *(os.path.realpath(os.path.join(ROOT, directory)) for directory in ("mappe", "schede", "cronache")),
    }
    for artifact_path in paths:
        if not isinstance(artifact_path, str) or not os.path.isfile(artifact_path):
            raise FileNotFoundError("L'esportazione non ha prodotto un file scaricabile.")
        resolved_path = os.path.realpath(artifact_path)
        if os.path.dirname(resolved_path) not in allowed_directories:
            raise ValueError("Il file generato si trova fuori dalle cartelle di esportazione consentite.")

    if not paths:
        raise FileNotFoundError("Nessun file è stato generato.")
    if len(paths) == 1:
        artifact_path = os.path.realpath(paths[0])
        filename = os.path.basename(artifact_path)
        content_type = "application/pdf" if filename.lower().endswith(".pdf") else "text/markdown; charset=utf-8"
        with open(artifact_path, "rb") as artifact:
            return filename, content_type, artifact.read()

    archive_buffer = io.BytesIO()
    with zipfile.ZipFile(archive_buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        used_names = set()
        for index, artifact_path in enumerate(paths, start=1):
            filename = os.path.basename(artifact_path)
            archive_name = filename
            if archive_name in used_names:
                stem, extension = os.path.splitext(filename)
                archive_name = f"{stem}_{index}{extension}"
            used_names.add(archive_name)
            archive.write(artifact_path, archive_name)
    return "schede_personaggi.zip", "application/zip", archive_buffer.getvalue()


REST_MARKER = re.compile(r"\[ESITO DM:\s*RIPOSO\b[^\]\r\n]*\]", re.IGNORECASE)
REST_PROMPT = (
    "\nRIPOSO NARRATIVO: se in questa risposta decidi che uno o più personaggi hanno COMPLETATO "
    "una o più notti intere di riposo, aggiungi un solo marcatore interno "
    "[ESITO DM: RIPOSO|NomeEsatto1,NomeEsatto2|N], con i soli personaggi che hanno completato "
    "tutte le N notti (da 1 a 30). Non includere i deceduti. Non emetterlo per riposi previsti, "
    "iniziati o interrotti, né per riposi già registrati nella cronaca o per narrare un comando /regola. "
    "Il motore calcola guarigione e slot e rimuove il marcatore. Riporta nei riquadri i PF prima "
    "del recupero: il motore li aggiornerà.\n"
)


def applica_riposo_lungo_web(adventure, heroes, nights=1):
    if "riposo_5e" not in regole_sessione.regole_attive(adventure):
        return game.applica_riposo_lungo_becmi(heroes, nights)
    report = []
    for _ in range(nights):
        for hero in heroes:
            if hero.get("deceduto"):
                continue
            report.append(regole_sessione.esegui_comando(
                adventure, heroes, f"/regola riposo lungo {shlex.quote(hero['nome'])}",
                game.trova_dati_classe, game.slot_incantesimi_per_cerchio,
            ))
            if hero["pf_attuali"] > 0:
                adventure["stato_dungeon"]["stato_regole_deterministiche"].setdefault(
                    "tiri_salvezza_morte", {}
                ).pop(hero["nome"], None)
    return report


def applica_riposo_narrato(response, adventure, party, consentito=True):
    markers = list(REST_MARKER.finditer(response))
    if not markers:
        return response
    response = REST_MARKER.sub("", response).strip()
    match = re.fullmatch(r"\[ESITO DM:\s*RIPOSO\|([^|\]\r\n]+)\|(\d+)\]", markers[0].group(), re.IGNORECASE)
    names = [name.strip() for name in match.group(1).split(",")] if match else []
    by_name = {hero["nome"].casefold(): hero for hero in party}
    keys = [name.casefold() for name in names]
    if (
        not consentito
        or len(markers) != 1
        or match is None
        or not 1 <= int(match.group(2)) <= 30
        or not all(key in by_name and not by_name[key].get("deceduto") for key in keys)
        or len(keys) != len(set(keys))
    ):
        return response + "\n\n[Il riposo non è stato applicato: esito del DM non valido o ambiguo. Usa /riposo lungo se necessario.]"
    heroes = [by_name[key] for key in keys]
    report = applica_riposo_lungo_web(adventure, heroes, int(match.group(2)))
    for hero in heroes:
        pattern = rf"(\[\s*{re.escape(hero['nome'])}\s*\|\s*PF:\s*)-?\d+(\s*/\s*\d+)"
        response = re.sub(pattern, lambda m: f"{m.group(1)}{hero['pf_attuali']}{m.group(2)}", response, flags=re.IGNORECASE)
    return response + "\n\n[Riposo completato - risultato del motore]\n" + "\n".join(report)


def execute_slash(adventure, party, action, actor_name=None):
    stripped = action.strip()
    lower = stripped.lower()
    eroi = party

    if lower in ("/help", "/aiuto", "/comandi", "/help pdf", "/comandi pdf"):
        if lower in ("/help pdf", "/comandi pdf"):
            text, _ = capture_console(lambda: game.aggiorna_manuale_comandi_pdf(forza=True, silenzioso=False))
        else:
            text = game.HELP_TESTO + (
                "\n\nComandi web per il DM:\n"
                "  /dm <messaggio>   Domanda o correzione fuori gioco, anche su più righe.\n"
                "  /info <messaggio> Alias di /dm.\n"
                "  /magia [personaggio] o /grimorio [personaggio]   Slot, preparati e incantesimi appresi.\n"
                "  /catalogo [personaggio]   Catalogo generale della classe, anche non appreso.\n"
                "  /livello   Verifica e applica eventuali avanzamenti dovuti per PE senza consumare un turno.\n"
                "  Nome: /memorizza <incantesimo> [| <preparato>]   Prepara o sostituisce un incantesimo dello stesso cerchio."
            )
        return True, text

    if lower in ("/livello", "/levelup"):
        selected = next((hero for hero in eroi if hero["nome"].casefold() == (actor_name or "").casefold()), None)
        if selected is None:
            return True, "Personaggio non trovato nel party."
        text, _ = capture_console(lambda: game.verifica_livello_comando(selected))
        return True, text

    if lower.startswith(("/inventario", "/zaino", "/equip")):
        command = lower.split(maxsplit=1)[0]
        name = stripped[len(command):].strip()
        if name and name.lower() not in ("party", "tutti"):
            selected = next((e for e in eroi if e["nome"].lower() == name.lower()), None)
            text, _ = capture_console(lambda: game.mostra_inventario(selected) if selected else print("Personaggio non trovato."))
        else:
            text, _ = capture_console(lambda: game.mostra_inventario_party(eroi))
        return True, text

    if lower == "/catalogo" or lower.startswith("/catalogo "):
        name = stripped[len("/catalogo"):].strip() or actor_name or ""
        selected = next((hero for hero in eroi if hero["nome"].casefold() == name.casefold()), None)
        if selected is None:
            return True, f"Personaggio non trovato: {name}."
        classe = selected["classe"].casefold()
        tipo = "arcano" if classe in ("mago", "elfo") else "divino" if classe in ("chierico", "druido", "paladino") else None
        if tipo is None:
            return True, f"{selected['nome']} non ha un catalogo di incantesimi per la sua classe."
        lines = [f"Catalogo generale {tipo} (non indica gli incantesimi appresi):"]
        lines.extend(f"  {nome} ({info['cerchio']}° cerchio) — {info['desc']}"
                     for nome, info in game.INCANTESIMI_DATABASE.items() if info["tipo"] == tipo)
        lines.append("Il creatore può aggiornare gli incantesimi appresi con la matita nel pannello Partita.")
        return True, "\n".join(lines)

    magic_commands = ("/magia", "/incantesimi", "/grimorio", "/spells")
    magic_command = next((command for command in magic_commands if lower == command or lower.startswith(command + " ")), None)
    if magic_command:
        name = stripped[len(magic_command):].strip()
        spellcasters = [
            hero for hero in eroi
            if game.slot_incantesimi_per_cerchio(
                hero["classe"], hero["livello"], hero.get("immortale", False)
            )
        ]
        if name:
            selected = next((hero for hero in eroi if hero["nome"].casefold() == name.casefold()), None)
            if selected is None:
                return True, f"Personaggio non trovato: {name}."
        else:
            selected = spellcasters[0] if spellcasters else (eroi[0] if eroi else None)
        if selected is None:
            return True, "Nessun personaggio disponibile nel party."
        text, _ = capture_console(lambda: game.mostra_grimorio_e_incantesimi(selected))
        return True, text

    if lower == "/regola" or lower.startswith("/regola "):
        text, _ = capture_console(lambda: print(game.esegui_comando_regola(adventure, eroi, stripped)))
        return True, text

    if lower.startswith("/lancia"):
        text, _ = capture_console(lambda: game.gestisci_comando_lancia(DB, eroi, adventure, stripped))
        return True, text

    if lower == "/memorizza" or lower.startswith("/memorizza "):
        selected = next((hero for hero in eroi if hero["nome"].casefold() == (actor_name or "").casefold()), None)
        if selected is None:
            return True, "Personaggio non trovato nel party."
        query = stripped[len("/memorizza"):].strip()
        if not query:
            return True, f"Uso: {selected['nome']}: /memorizza <nome incantesimo> [| <incantesimo da sostituire>]. Consulta /magia {selected['nome']} per gli incantesimi appresi."
        parts = [part.strip() for part in query.split("|")]
        if len(parts) > 2 or any(not part for part in parts):
            return True, "Sintassi: /memorizza <nuovo incantesimo> [| <incantesimo da sostituire>]."
        query = parts[0]
        previous = parts[1] if len(parts) == 2 else ""
        available = game.incantesimi_disponibili_per_eroe(selected)
        matches = [name for name in available if name.casefold() == query.casefold()]
        if not matches:
            matches = [name for name in available if query.casefold() in name.casefold()]
        if len(matches) != 1:
            return True, "Incantesimo non appreso, non disponibile o non univoco. Consulta /magia."
        spell = matches[0]
        try:
            return True, game.prepara_incantesimo(selected, spell, previous)
        except ValueError as exc:
            return True, str(exc)

    if lower.startswith("/torcia"):
        subcmd = stripped[len("/torcia"):].strip()
        text, _ = capture_console(
            lambda: game.gestisci_comando_torcia(DB, eroi, adventure, subcmd, actor_name=actor_name)
        )
        return True, text

    if lower == "/ambiente" or lower.startswith("/ambiente "):
        subcmd = stripped[len("/ambiente"):].strip()
        valid = ("taverna", "locanda", "osteria", "luce", "citta", "città", "villaggio", "giorno", "sole",
                 "dungeon", "sotterraneo", "cripta", "caverna", "buio", "notte", "auto", "ripristina", "reset")
        if subcmd.casefold() not in valid:
            return True, "Uso: /ambiente taverna, citta, giorno, dungeon, notte oppure auto."
        text, _ = capture_console(lambda: game.gestisci_comando_ambiente(DB, adventure, subcmd))
        return True, text

    if lower.startswith("/incontri"):
        subcmd = stripped[len("/incontri"):].strip()
        text, _ = capture_console(lambda: game.gestisci_comando_incontri(DB, adventure, subcmd))
        return True, text

    if lower.startswith("/modalita"):
        subcmd = stripped[len("/modalita"):].strip()
        text, _ = capture_console(lambda: game.gestisci_comando_modalita(DB, adventure, subcmd))
        return True, text

    if lower == "/riposo" or lower.startswith("/riposo "):
        tipo = lower[len("/riposo"):].strip()
        if tipo not in ("breve", "lungo"):
            return True, "Uso: /riposo breve oppure /riposo lungo (per il party)."
        if "riposo_5e" in regole_sessione.regole_attive(adventure):
            if tipo == "breve":
                return True, 'Con riposo 5e usa /regola riposo breve "Nome PG" <dadi vita>.'
            return True, "\n".join(applica_riposo_lungo_web(adventure, eroi))
        text, narrato = capture_console(lambda: game.gestisci_comando_riposo(
            DB, eroi, adventure, scelta="1" if tipo == "breve" else "2"
        ))
        return True, text + ("\n" + narrato if narrato else "")

    if lower in ("/scheda pdf", "/schedapdf"):
        text, _ = capture_console(lambda: print(game.esporta_scheda_pdf_a4(eroi[0])))
        return True, text

    if lower.startswith("/mappa pdf") or lower.startswith("/mappapdf") or lower == "/esporta mappa":
        text, _ = capture_console(lambda: print(game.esporta_mappa_pdf_a4(adventure, eroi)))
        return True, text

    if lower.startswith("/esporta"):
        subcommand = lower[len("/esporta"):].strip()
        if subcommand in ("mappa", "mappapdf"):
            text, _ = capture_console(lambda: print(game.esporta_mappa_pdf_a4(adventure, eroi)))
        elif subcommand in ("scheda", "schede", "schedapdf"):
            text, _ = capture_console(lambda: [print(game.esporta_scheda_pdf_a4(hero)) for hero in eroi])
        else:
            text, _ = capture_console(lambda: print(game.esporta_cronaca_avventura(DB, adventure, eroi)))
        return True, text

    if lower in ("/suoni", "/suoni test", "/suoni prova", "/audio", "/audio test", "/audio prova"):
        command = lower.split(maxsplit=1)[0]
        sub = lower[len(command):].strip()
        if sub in ("test", "prova"):
            text, _ = capture_console(game.testa_effetti_sonori)
        else:
            game.SUONI_ATTIVI = not game.SUONI_ATTIVI
            text = "Effetti sonori attivi." if game.SUONI_ATTIVI else "Effetti sonori disattivati."
        return True, text

    if stripped.startswith("/") and not re.fullmatch(r"/\d*d\d+(?:[+-]\d+)?", lower):
        return True, "Comando non riconosciuto o non disponibile sul web. Usa /help per i comandi disponibili."
    return False, ""


AMBIENTE_PROMPT = (
    "\nILLUMINAZIONE: indica l'ambiente effettivo del party alla fine della scena con "
    "[Ambiente: taverna], [Ambiente: giorno] per esterni illuminati, oppure "
    "[Ambiente: buio] per dungeon, interni bui o esterni notturni. "
    "Non indicare un luogo soltanto menzionato o una destinazione non raggiunta.\n"
)


def aggiorna_ambiente_web(adventure, response):
    state = adventure.setdefault("stato_dungeon", {})
    light, name, manual = game.rileva_ambiente_e_luce(response, st_attuale=state)
    state.update(luce_ambientale=light, ambiente_nome=name, ambiente_manuale=manual)
    if light:
        adventure["buio_totale"] = False


LOOT_MARKER = re.compile(r"\[ESITO DM:\s*(?:TESORO|OGGETTO|ACQUISTO)\b[^\]\r\n]*\]", re.IGNORECASE)
PAGAMENTO_ESPRESSO = re.compile(
    r"\b(?:pag\w*|spend\w*|porg\w*|consegn\w*|vers\w*|don\w*|ced\w*|offr\w*|compr\w*|acquist\w*|estragg\w*|estrae|estra[ir]\w*)\b"
    r"[^\n.!?]{0,80}?\b(\d{1,9})\s*(?:monete(?:\s+d['’]oro)?|mo)\b", re.IGNORECASE
)
LOOT_PROMPT = (
    "\nTESORI E INVENTARIO: quando un totale di monete d'oro viene realmente raccolto come bottino "
    "comune, usa il protocollo RICOMPENSA DM; non emettere ESITO DM: TESORO. "
    "Il motore divide il totale tra i partecipanti e assegna il resto al capo spedizione; "
    "il bonus PE per MO è applicato soltanto se previsto dalla partita. "
    "Non aggiungere il totale a ciascun personaggio. "
    "Quando un oggetto viene effettivamente assegnato a un personaggio, usa un evento "
    "RICOMPENSA DM di tipo oggetto con il nome, la quantità e il destinatario precisi. "
    "Per un acquisto completato il cui pagamento è esplicitamente richiesto dal giocatore, emetti "
    "[ESITO DM: ACQUISTO|NomeEsatto|prezzo_in_MO|oggetto]. Non emettere TESORO o OGGETTO "
    "per le stesse monete o lo stesso oggetto: pagamenti, donazioni e trasferimenti non sono bottino "
    "e non danno PE. Se importo, destinatario o acquisto sono incerti chiedi conferma. "
    "Non assegnare oggetti semplicemente scoperti, né duplicare eventi già avvenuti; "
    "se il destinatario è incerto chiedi ai giocatori. I marcatori vengono rimossi "
    "e il motore riporta i risultati registrati. Per correzioni fuori gioco usa i riquadri.\n"
)


def applica_bottino_dm(response, party, adventure, allow_treasure=True, player_action="", actor_name=""):
    markers = list(LOOT_MARKER.finditer(response))
    treasure = [item for item in markers if re.match(r"\[ESITO DM:\s*TESORO\b", item.group(), re.IGNORECASE)]
    purchases = [item for item in markers if re.match(r"\[ESITO DM:\s*ACQUISTO\b", item.group(), re.IGNORECASE)]
    objects = [item for item in markers if item not in treasure and item not in purchases]
    payment_matches = list(PAGAMENTO_ESPRESSO.finditer(player_action))
    response = LOOT_MARKER.sub("", response).strip()
    report = []
    if payment_matches or purchases:
        match = re.fullmatch(r"\[ESITO DM:\s*ACQUISTO\|([^|\]\r\n]{1,60})\|(\d{1,9})\|([^|\]\r\n]{1,200})\]", purchases[0].group(), re.IGNORECASE) if len(purchases) == 1 else None
        hero = next((h for h in party if h['nome'].casefold() == actor_name.casefold()), None)
        if match is None or hero is None or not hero:
            report.append("Pagamento non registrato: acquisto non confermato, indicazioni ambigue o fondi insufficienti. Verifica e usa la matita del creatore.")
        elif (
            not allow_treasure
            or len(payment_matches) != 1
            or treasure
            or objects
            or hero.get('deceduto')
            or match.group(1).strip().casefold() != actor_name.casefold()
            or int(match.group(2)) != int(payment_matches[0].group(1))
            or int(match.group(2)) <= 0
            or not match.group(3).strip()
            or hero['mo'] < int(match.group(2))
        ):
            report.append("Pagamento non registrato: acquisto non confermato, indicazioni ambigue o fondi insufficienti. Verifica e usa la matita del creatore.")
        else:
            price, item = int(match.group(2)), match.group(3).strip()
            hero['mo'] -= price
            hero.setdefault('equip', []).append(item)
            report.append(f"{hero['nome']}: -{price} MO; aggiunto {item} all'inventario. Nessun PE per il pagamento.")
        treasure = []
        objects = []
    if treasure:
        match = re.fullmatch(r"\[ESITO DM:\s*TESORO\|(\d{1,9})\]", treasure[0].group(), re.IGNORECASE)
        recipients = [hero for hero in party if not hero.get("deceduto")]
        if not allow_treasure or len(treasure) != 1 or not match or int(match.group(1)) <= 0 or not recipients:
            report.append("Tesoro non applicato: indicazione del DM non valida o ambigua; verifica e correggi manualmente.")
        else:
            total = int(match.group(1))
            leader = next((hero for hero in recipients if hero['nome'].casefold() == str(adventure.get('eroe', '')).casefold()), recipients[0])
            share, remainder = divmod(total, len(recipients))
            entries = []
            state = adventure.get('stato_dungeon', {})
            gold_xp = not state.get('ricompense_versione') or 'pe_oro' in regole_sessione.regole_attive(adventure)
            for hero in recipients:
                awarded = share + (remainder if hero is leader else 0)
                hero['mo'] += awarded
                if gold_xp:
                    hero['pe'] += awarded
                entries.append(f"{hero['nome']}: +{awarded} MO" + (f" e +{awarded} PE" if gold_xp else ""))
            report.append(f"Tesoro di {total} MO ripartito (resto a {leader['nome']}): " + '; '.join(entries) + '.')
    seen = set()
    for marker in objects:
        match = re.fullmatch(r"\[ESITO DM:\s*OGGETTO\|([^|\]\r\n]{1,60})\|([^|\]\r\n]{1,200})\]", marker.group(), re.IGNORECASE)
        if not match:
            report.append("Oggetto non registrato: indicazione del DM non valida; verifica e correggi manualmente.")
            continue
        name, item = (part.strip() for part in match.groups())
        hero = next((hero for hero in party if hero['nome'].casefold() == name.casefold()), None)
        key = (name.casefold(), item.casefold())
        if not hero or hero.get('deceduto') or not item or key in seen:
            report.append(f"Oggetto non registrato per {name}: destinatario o indicazione non valida o duplicata.")
            continue
        seen.add(key)
        if any(existing.strip().casefold() == item.casefold() for existing in hero.get('equip', [])):
            report.append(f"{name}: {item} è già presente nell'inventario; non duplicato.")
            continue
        hero.setdefault('equip', []).append(item)
        report.append(f"{hero['nome']}: aggiunto {item} all'inventario.")
    if markers or payment_matches:
        for party_hero in party:
            pattern = rf"(\[\s*{re.escape(party_hero['nome'])}\s*\|[^\]\r\n]*?\|\s*MO:\s*)\d+(\s*\|\s*PE:\s*)\d+"
            response = re.sub(pattern, lambda m: f"{m.group(1)}{party_hero['mo']}{m.group(2)}{party_hero['pe']}", response, flags=re.IGNORECASE)
    if report:
        response += "\n\n[Bottino - risultato del motore]\n" + "\n".join(report)
    return response


def applica_risposta_dm(response, party, adventure, death_saves_enabled, is_rule_resolution=False, allow_rest=True, direct_dm=False, player_action="", actor_name=""):
    previously_alive = {
        hero["nome"]: not hero.get("deceduto", False) and hero["pf_attuali"] > 0
        for hero in party
    }
    treasure_present = any(re.match(r"\[ESITO DM:\s*TESORO\b", marker.group(), re.IGNORECASE) for marker in LOOT_MARKER.finditer(response))
    gold_increase = any(
        any(int(match.group(1)) > hero['mo'] for match in re.finditer(
            rf"\[\s*{re.escape(hero['nome'])}\s*\|[^\]\r\n]*?\|\s*MO:\s*(\d+)", response, re.IGNORECASE
        )) for hero in party
    )
    payment_present = bool(PAGAMENTO_ESPRESSO.search(player_action)) or any(
        re.match(r"\[ESITO DM:\s*ACQUISTO\b", marker.group(), re.IGNORECASE) for marker in LOOT_MARKER.finditer(response)
    )
    reward_present = bool(ricompense_web.MARKER.search(response))
    block_gold = treasure_present or payment_present or reward_present or (gold_increase and not direct_dm)
    unregistered_balances = not direct_dm and not (treasure_present or payment_present or reward_present) and any(
        any(int(match.group(1)) != hero['mo'] or int(match.group(2)) != hero['pe'] for match in re.finditer(
            rf"\[\s*{re.escape(hero['nome'])}\s*\|[^\]\r\n]*?\|\s*MO:\s*(\d+)\s*\|\s*PE:\s*(\d+)", response, re.IGNORECASE
        )) for hero in party
    )
    invalid_pf = []
    if not is_rule_resolution:
        for hero in party:
            match = re.search(rf"\[\s*{re.escape(hero['nome'])}\s*\|\s*PF:\s*(-?\d+)\s*/\s*(\d+)", response, re.IGNORECASE)
            if match and (int(match.group(2)) <= 0 or int(match.group(1)) > int(match.group(2))):
                invalid_pf.append(hero['nome'])
        game.aggiorna_party_da_riquadro(party, response, adventure, aggiorna_mo_pe=direct_dm and not block_gold, solo_nominativi=True, avanzamento_automatico=False)
    response = game.applica_decisioni_resurrezione_dm(
        response, party, adventure, leggi_riquadri=not is_rule_resolution
    )
    for hero in party:
        if hero["pf_attuali"] <= 0 and not death_saves_enabled and not hero.get("deceduto"):
            hero["deceduto"] = True
            hero["avventura_morte"] = adventure["titolo"]
        elif previously_alive[hero["nome"]] and hero.get("deceduto"):
            hero["avventura_morte"] = adventure["titolo"]
    if treasure_present and not payment_present:
        response = re.sub(r"\[ESITO DM:\s*TESORO\b[^\]\r\n]*\]", "", response, flags=re.IGNORECASE)
        response += "\n\n[Tesoro non registrato con il vecchio formato: chiedi al DM un evento di ricompensa identificato.]"
    if not payment_present and re.search(r"\[ESITO DM:\s*OGGETTO\b", response, re.IGNORECASE):
        response = re.sub(r"\[ESITO DM:\s*OGGETTO\b[^\]\r\n]*\]", "", response, flags=re.IGNORECASE)
        response += "\n\n[Oggetto non registrato con il vecchio formato: chiedi al DM un evento di ricompensa identificato.]"
    response = applica_bottino_dm(response, party, adventure, allow_treasure=not is_rule_resolution,
                                  player_action=player_action, actor_name=actor_name)
    if not direct_dm or block_gold:
        for hero in party:
            pattern = rf"(\[\s*{re.escape(hero['nome'])}\s*\|[^\]\r\n]*?\|\s*MO:\s*)\d+(\s*\|\s*PE:\s*)\d+"
            response = re.sub(pattern, lambda m: f"{m.group(1)}{hero['mo']}{m.group(2)}{hero['pe']}", response, flags=re.IGNORECASE)
    if block_gold and not treasure_present and not payment_present and not reward_present:
        response += "\n\n[Bottino non registrato: il DM non ha specificato il totale da ripartire. Chiedi chiarimenti o usa la modifica del creatore.]"
    elif unregistered_balances:
        response += "\n\n[La variazione di MO o PE nel riquadro non è stata registrata: manca un evento verificabile. Chiedi chiarimenti o usa la modifica del creatore.]"
    if invalid_pf:
        response += "\n\n[PF non registrati per " + ", ".join(invalid_pf) + ": il riquadro del DM contiene valori non validi. Chiedi una correzione o usa la matita del creatore.]"
    return applica_riposo_narrato(response, adventure, party, consentito=allow_rest and not is_rule_resolution)


def ironsworn_narrate(adventure, party, key, text, desc):
    """Registra il messaggio del giocatore e fa narrare la risposta al DM AI."""
    adventure["storia"].append({"role": "user", "parts": [{"text": text}]})
    with LOCK:
        DB.aggiungi_messaggio(adventure["id"], "user", text)
    response = game.chiama_gemini(
        adventure["storia"], key, ironsworn_avventura.prompt_sistema(adventure, party),
        pdf_path=scanned_module_path(adventure), desc_attesa=desc,
    )
    adventure["storia"].append({"role": "model", "parts": [{"text": response}]})
    with LOCK:
        DB.aggiungi_messaggio(adventure["id"], "model", response)
        DB.salva_metadati_avventura(adventure)


def perform_ironsworn_action(adventure, action, user):
    adventure_id = adventure["id"]
    if not AUTH_STORE.is_member(user["id"], adventure_id):
        return 403, {"error": "Unisciti all'avventura prima di inviare azioni."}

    party = ironsworn_party(adventure)
    names = [pg["nome"] for pg in party]
    owned = {pg["nome"] for pg in party if IRONSWORN_DB.proprietario(pg["nome"]) == user["id"]}
    alive_owned = {name for name in owned if not next(pg for pg in party if pg["nome"] == name).get("morto")}
    cemetery_error = {"error": "Questo personaggio è nel cimitero e non può più giocare."}
    not_yours_error = {"error": "Puoi agire solo con un tuo personaggio vivo presente nel party."}

    command = ironsworn_avventura.tipo_comando(action)
    action = web_sicurezza.pulisci_azione_utente(action)
    if command in ironsworn_avventura.COMANDI_DM:
        question = action.strip()[len(command) + 1:].strip()
        if not question:
            return 400, {"error": "Scrivi una domanda dopo /dm o /info."}
        key = api_key_active()
        if not key:
            return 400, {"error": "Chiave Gemini non configurata."}
        ironsworn_narrate(
            adventure, party, key,
            f"[Domanda fuori gioco - {user['username']}] {question}\n(Rispondi direttamente, senza far avanzare la scena.)",
            "sta rispondendo alla domanda",
        )
        return 200, {"ok": True, "adventure": adventure_view(adventure, user)}

    actor = AUTH_STORE.member_character(user["id"], adventure_id)
    requested, action = ironsworn_avventura.separa_attore(action, names)
    if requested:
        actor = requested
    actor = next((name for name in names if actor and name.casefold() == actor.casefold()), None)

    if actor is None or actor not in alive_owned:
        if requested:
            return 403, cemetery_error if actor in owned else not_yours_error
        actor = next((name for name in names if name in alive_owned), None)
        if actor is None:
            return 403, cemetery_error if owned else not_yours_error
    AUTH_STORE.set_member_character(user["id"], adventure_id, actor)

    command = ironsworn_avventura.tipo_comando(action)
    narrative = command is None or command in ironsworn_avventura.COMANDI_NARRATIVI
    key = api_key_active() if narrative else None
    if narrative and not key:
        return 400, {"error": "Chiave Gemini non configurata."}
    if command is None:
        ironsworn_narrate(adventure, party, key, f"[{actor}] {action}", "sta valutando la scena")
        return 200, {"ok": True, "adventure": adventure_view(adventure, user)}

    output = ironsworn_avventura.esegui(adventure, party, actor, action)
    with LOCK:
        for pg in party:
            IRONSWORN_DB.salva(pg)
        DB.salva_metadati_avventura(adventure)
    if narrative:
        try:
            ironsworn_narrate(
                adventure, party, key,
                f"[{actor}] {action}\n[ESITO DEL MOTORE]\n{web_sicurezza.proteggi_esito_motore(output)}",
                "sta narrando l'esito",
            )
        except Exception:
            pass
    return 200, {"ok": True, "output": output, "slash": True, "adventure": adventure_view(adventure, user)}


def create_ironsworn_adventure(user, data):
    names = []
    for raw in data.get("party") or []:
        name = str(raw).strip()
        if name and name.casefold() not in {n.casefold() for n in names}:
            names.append(name)
    if not names:
        return 400, {"error": "Seleziona almeno un personaggio."}
    party = []
    for name in names:
        pg = IRONSWORN_DB.carica(name)
        if pg is None or IRONSWORN_DB.proprietario(name) != user["id"]:
            return 403, {"error": "Puoi avviare un'avventura solo con i tuoi personaggi Ironsworn."}
        if pg.get("morto"):
            return 403, {"error": "Un personaggio nel cimitero non può partecipare a una nuova avventura."}
        party.append(pg)
    key = api_key_active()
    if not key:
        return 400, {"error": "Chiave Gemini non configurata."}

    module_name = str(data.get("modulo", "")).strip()
    from_oracle = module_name == ironsworn_avventura.INIZIO_ORACOLO
    if from_oracle:
        module_name = ""
    module_pdf = module_text = ""
    if module_name:
        module_path = os.path.join(ironsworn_fork.CARTELLE_MODULI[ironsworn_fork.MOTORE_IRONSWORN], os.path.basename(module_name))
        if os.path.isfile(module_path):
            module_pdf = os.path.basename(module_path)
            module_text, b64 = game.prepara_contenuto_modulo(module_path)
            if not module_text and b64:
                module_pdf = os.path.abspath(module_path)
            elif not module_text:
                raise ValueError("Il modulo PDF non contiene testo estraibile ed è troppo grande per essere analizzato.")
    title = str(data.get("titolo", "")).strip()
    if not title:
        title = (
            os.path.splitext(os.path.basename(module_name))[0].replace("_", " ").replace("-", " ")
            if module_name else (ironsworn_avventura.TITOLO_ORACOLO if from_oracle
                                 else ironsworn_avventura.SCENARIO_PREDEFINITO[0])
        )
    adventure = {
        "id": "adv_" + uuid.uuid4().hex[:12],
        "titolo": title,
        "eroe": party[0]["nome"],
        "party": [pg["nome"] for pg in party],
        "data": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "storia": [],
        "note": "",
        "modulo_pdf": module_pdf,
        "modulo_testo": module_text,
        "stato_dungeon": {
            "motore": ironsworn_fork.MOTORE_IRONSWORN,
            "modalita_gioco": "interattiva",
            "regole_aggiuntive": [],
        },
    }
    ironsworn_avventura.stato_avventura(adventure)
    if from_oracle:
        prompt = ironsworn_avventura.prompt_da_oracolo(party, ironsworn_avventura.genera_spunto())
    else:
        prompt = ironsworn_avventura.prompt_iniziale(party, title if module_name or data.get("titolo") else None)
    adventure["storia"] = []
    with LOCK:
        DB.salva_metadati_avventura(adventure)
        AUTH_STORE.add_member(user["id"], adventure["id"])
        AUTH_STORE.set_member_character(user["id"], adventure["id"], party[0]["nome"])
        AUTH_STORE.add_adventure_owner(user["id"], adventure["id"])
    try:
        ironsworn_narrate(adventure, party, key, prompt, "sta generando la scena iniziale")
    except Exception:
        with LOCK:
            DB.elimina_avventura(adventure["id"])
            AUTH_STORE.remove_adventure(adventure["id"])
        raise
    return 200, {"ok": True, "adventure": adventure_view(adventure, user)}


def perform_action(adventure_id, action, user):
    with adventure_lock_for(adventure_id):
        with LOCK:
            adventure = safe_adventures().get(adventure_id)
            if not adventure:
                return 404, {"error": "Avventura non trovata."}
            is_ironsworn = adventure_engine(adventure) == ironsworn_fork.MOTORE_IRONSWORN
        if is_ironsworn:
            return perform_ironsworn_action(adventure, action, user)
        with LOCK:
            party = get_party(adventure, safe_characters())
        if not AUTH_STORE.is_member(user["id"], adventure_id):
            return 403, {"error": "Unisciti all'avventura prima di inviare azioni."}
        direct_dm = re.match(r"^/(?:dm|info)(?=\s|$)", action, re.IGNORECASE)
        if direct_dm:
            question = action[direct_dm.end():].strip()
            if not question:
                return 400, {"error": "Scrivi una domanda dopo /dm o /info."}
            if "[LANCIO INCANTESIMO AUTORIZZATO DAL MOTORE:" in question.upper():
                return 400, {"error": "Il testo di autorizzazione al lancio è riservato al motore; usa /lancia."}
            key = api_key_active()
            if not key:
                return 400, {"error": "Chiave Gemini non configurata."}
            module_attachment = scanned_module_path(adventure)
            message = f"[Domanda al DM - {user['username']}] {question}"
            adventure["storia"].append({"role": "user", "parts": [{"text": message}]})
            with LOCK:
                DB.aggiungi_messaggio(adventure_id, "user", message)
            response = game.chiama_gemini(
                adventure["storia"], key,
                game.costruisci_system_prompt(party, adventure) + LOOT_PROMPT
                + "\nDOMANDA FUORI GIOCO: rispondi direttamente al giocatore e gestisci eventuali correzioni richieste. "
                  "Non attribuire azioni ai personaggi, non far avanzare il tempo, non consumare risorse, "
                  "non narrare riposi o lanci di incantesimi. Riporta eventuali correzioni nei riquadri del party.\n",
                pdf_path=module_attachment,
                desc_attesa="sta rispondendo alla domanda",
            )
            death_saves_enabled = "morte_5e" in regole_sessione.regole_attive(adventure)
            response = applica_risposta_dm(response, party, adventure, death_saves_enabled, allow_rest=False, direct_dm=True)
            if ricompense_web.MARKER.search(response) or ricompense_web.INCONTRO_MARKER.search(response):
                response = ricompense_web.INCONTRO_MARKER.sub("", ricompense_web.MARKER.sub("", response)).strip()
                response += "\n\n[Nessun evento di ricompensa è stato registrato durante la domanda fuori gioco.]"
            adventure["storia"].append({"role": "model", "parts": [{"text": response}]})
            with LOCK:
                for hero in party:
                    DB.salva_personaggio(hero, permette_zero_pf=death_saves_enabled)
                DB.aggiungi_messaggio(adventure_id, "model", response)
                DB.salva_metadati_avventura(adventure)
            return 200, {"ok": True, "adventure": adventure_view(adventure, user)}
        party_names = adventure.get("party") or [adventure.get("eroe", "Valen di Corvobianco")]
        character_name = AUTH_STORE.member_character(user["id"], adventure_id)
        owned_names = {name.casefold() for name in AUTH_STORE.character_names(user["id"])}
        party_names_normalized = {name.casefold() for name in party_names}
        if not character_name or character_name.casefold() not in owned_names or character_name.casefold() not in party_names_normalized:
            character_name = next((name for name in party_names if name.casefold() in owned_names), None)
            if not character_name:
                return 409, {"error": "Non è possibile identificare il tuo personaggio in questa avventura. Contatta il proprietario della sessione."}
            AUTH_STORE.set_member_character(user["id"], adventure_id, character_name)

        party_actions = parse_party_action_lines(action, party_names)
        if party_actions == []:
            return 400, {"error": "Ogni riga deve iniziare con il nome di un personaggio del party, seguito dalla sua azione. Per una domanda diretta usa /dm seguito dal messaggio."}
        if party_actions is not None:
            multi_actor_actions = True
            for requested_actor, actor_action in party_actions:
                if requested_actor.casefold() not in owned_names:
                    return 403, {"error": f"Non puoi agire con il personaggio {requested_actor}: non è associato al tuo account."}
                if actor_action.startswith("/"):
                    return 400, {"error": "I comandi con / vanno inviati separatamente; le azioni dei personaggi possono essere inviate insieme."}
                actor = next((hero for hero in party if hero["nome"].casefold() == requested_actor.casefold()), None)
                if actor is None or actor.get("deceduto") or actor["pf_attuali"] <= 0:
                    return 403, {"error": f"{requested_actor} non è cosciente e non può agire."}
            action = "\n".join(f"[{name}] {actor_action}" for name, actor_action in party_actions)
        else:
            multi_actor_actions = False
            actor_override = action_actor_override(action, party_names)
            if actor_override:
                requested_actor, action = actor_override
                if requested_actor.casefold() not in owned_names:
                    return 403, {"error": f"Non puoi agire con il personaggio {requested_actor}: non è associato al tuo account."}
                character_name = requested_actor
        if "[LANCIO INCANTESIMO AUTORIZZATO DAL MOTORE:" in action.upper():
            return 400, {"error": "Il testo di autorizzazione al lancio è riservato al motore; usa /lancia."}

        selected_character = next(
            (hero for hero in party if hero["nome"].casefold() == character_name.casefold()),
            None,
        )
        if selected_character is None:
            return 403, {"error": "Questo personaggio è nel cimitero e non può più giocare."}
        character_name = selected_character["nome"]
        death_saves_enabled = "morte_5e" in regole_sessione.regole_attive(adventure)
        slash_parts = action.strip().lower().split(maxsplit=2)
        is_rule_command = bool(slash_parts and slash_parts[0] == "/regola")
        is_rule_resolution = (
            is_rule_command and len(slash_parts) > 1
            and slash_parts[1] not in ("help", "aiuto")
        )
        is_death_save_action = is_rule_resolution and slash_parts[1] == "morte"
        if selected_character.get("deceduto") or (
            selected_character["pf_attuali"] <= 0
            and not (death_saves_enabled and is_death_save_action)
        ):
            return 403, {"error": "Questo personaggio è nel cimitero e non può più giocare."}

        key = api_key_active() if is_rule_resolution else None
        if is_rule_resolution and not key:
            return 400, {"error": "Chiave Gemini non configurata."}
        if is_rule_resolution:
            scanned_module_path(adventure)

        spell_command, spell_output, authorized_spell_action = resolve_web_spell_cast(
            action, party, character_name
        )
        if spell_command and not authorized_spell_action:
            return 200, {
                "ok": True,
                "output": spell_output,
                "slash": True,
                "adventure": adventure_view(adventure, user),
            }
        if not spell_command and is_unverified_spell_cast(action):
            return 200, {
                "ok": True,
                "output": f"Lancio non eseguito: usa {character_name}: /lancia <incantesimo> per verificare preparazione e slot.",
                "slash": True,
                "adventure": adventure_view(adventure, user),
            }
        if authorized_spell_action:
            if key is None:
                key = api_key_active()
            if not key:
                return 400, {"error": "Chiave Gemini non configurata."}
            scanned_module_path(adventure)
            with LOCK:
                DB.salva_personaggio(selected_character, permette_zero_pf=death_saves_enabled)
            action = authorized_spell_action
            slash, slash_output = False, ""
        else:
            with LOCK:
                if action.strip().casefold() in ("/livello", "/levelup"):
                    fresh = safe_characters().get(character_name)
                    if fresh is None or fresh.get("deceduto") or fresh["pf_attuali"] <= 0:
                        return 403, {"error": "Il personaggio non è più disponibile per avanzare di livello."}
                    party[party.index(selected_character)] = fresh
                    selected_character = fresh
                slash, slash_output = execute_slash(adventure, party, action, actor_name=character_name)
                if slash:
                    heroes_to_save = [selected_character] if action.strip().casefold() in ("/livello", "/levelup") else party
                    for hero in heroes_to_save:
                        if not hero.get("deceduto") and hero["pf_attuali"] <= 0 and not death_saves_enabled:
                            hero["avventura_morte"] = adventure["titolo"]
                        DB.salva_personaggio(hero, permette_zero_pf=death_saves_enabled)
                    DB.salva_metadati_avventura(adventure)
        rule_result = ""
        if slash and not is_rule_resolution:
            clean_output = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", slash_output)
            rest_command = action.strip().lower()
            if rest_command == "/riposo lungo" or (
                rest_command == "/riposo breve" and "riposo_5e" not in regole_sessione.regole_attive(adventure)
            ):
                request_text = f"[{character_name}] {action}"
                rest_text = "[Riposo completato - risultato del motore]\n" + clean_output.strip()
                adventure["storia"].extend([
                    {"role": "user", "parts": [{"text": request_text}]},
                    {"role": "model", "parts": [{"text": rest_text}]},
                ])
                with LOCK:
                    DB.aggiungi_messaggio(adventure_id, "user", request_text)
                    DB.aggiungi_messaggio(adventure_id, "model", rest_text)
            return 200, {"ok": True, "output": clean_output, "slash": True, "adventure": adventure_view(adventure, user)}
        if is_rule_resolution:
            rule_result = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", slash_output).strip()

        if key is None:
            key = api_key_active()
        if not key:
            return 400, {"error": "Chiave Gemini non configurata."}
        module_attachment = scanned_module_path(adventure)

        player_action = action
        st_d = adventure.setdefault("stato_dungeon", {})
        turn = game.conta_turni_storia(adventure) + 1
        encounter = game.verifica_incontro_errante(adventure, turn)
        if encounter:
            action += "\n" + encounter
        if st_d.get("modalita_gioco") == "classica" and not is_rule_resolution:
            action += "\n" + "\n".join(
                batch["testo"] for batch in game.genera_batteria_party(party, adventure)
            )
        if rule_result:
            action += (
                "\n\n[TIRI REALI - ESITO DETERMINISTICO AUTOREVOLE]\n"
                f"{rule_result}\n"
                "Il DM deve applicare questo esito senza ricalcolare o alterare i tiri."
            )
        if adventure.get("buio_totale"):
            action += "\n[STATO AMBIENTALE: BUIO TOTALE.]"

        if not multi_actor_actions:
            action = f"[{character_name}] {action}"
        adventure["storia"].append({"role": "user", "parts": [{"text": action}]})
        with LOCK:
            DB.aggiungi_messaggio(adventure_id, "user", action)
            DB.salva_metadati_avventura(adventure)

        with LOCK:
            reward_prompt = ricompense_web.prompt(DB.conn, adventure_id)
        response = game.chiama_gemini(
            adventure["storia"], key,
            game.costruisci_system_prompt(party, adventure) + REST_PROMPT + LOOT_PROMPT + AMBIENTE_PROMPT + reward_prompt,
            pdf_path=module_attachment,
            desc_attesa="sta valutando la scena",
        )
        aggiorna_ambiente_web(adventure, response)
        payment_detected = bool(PAGAMENTO_ESPRESSO.search(player_action) or re.search(
            r"\[ESITO DM:\s*ACQUISTO\b", response, re.IGNORECASE
        ))
        with LOCK:
            current = safe_characters()
            for hero in party:
                if hero['nome'] in current:
                    hero['pe'], hero['mo'] = current[hero['nome']]['pe'], current[hero['nome']]['mo']
                    hero['equip'] = list(current[hero['nome']]['equip'])
            warnings = game.aggiorna_tempo_e_torce(adventure, party)
            response = applica_risposta_dm(response, party, adventure, death_saves_enabled, is_rule_resolution,
                                          player_action=player_action, actor_name="" if multi_actor_actions else character_name)
            for hero in party:
                DB.salva_personaggio(hero, permette_zero_pf=death_saves_enabled)
            state = adventure.get('stato_dungeon', {})
            bonus_mo = not state.get('ricompense_versione') or 'pe_oro' in regole_sessione.regole_attive(adventure)
            with DB.conn:
                response = ricompense_web.applica(DB.conn, adventure, party, response, bonus_mo,
                                                 consentito=not payment_detected)
            if warnings:
                response += "\n\n" + "\n".join(re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", warning) for warning in warnings)
            adventure["storia"].append({"role": "model", "parts": [{"text": response}]})
            DB.aggiungi_messaggio(adventure_id, "model", response)
            DB.salva_metadati_avventura(adventure)
        result = {"ok": True, "adventure": adventure_view(adventure, user)}
        if rule_result:
            result["rule_result"] = rule_result
        return 200, result


def build_api_state(user):
    with LOCK:
        adventures = safe_adventures()
        characters = safe_characters()
    owned_names = AUTH_STORE.character_names(user["id"])
    owned_name_keys = {name.casefold() for name in owned_names}
    online_adventures = AUTH_STORE.online_adventure_ids()
    visible_character_keys = set(owned_name_keys)
    for adventure in adventures.values():
        if (adventure_engine(adventure) == ironsworn_fork.MOTORE_DND
                and adventure["id"] in online_adventures and AUTH_STORE.is_member(user["id"], adventure["id"])):
            visible_character_keys.update(
                name.casefold() for name in (adventure.get("party") or [adventure.get("eroe", "")])
            )
    visible_characters = [
        {**character, "owned_by_current_user": name.casefold() in owned_name_keys}
        for name, character in characters.items()
        if name.casefold() in visible_character_keys
    ]
    key = api_key_active()
    adventure_data = []
    for adventure in adventures.values():
        if adventure["id"] not in online_adventures:
            continue
        view = adventure_view(adventure, user)
        view["joined"] = AUTH_STORE.is_member(user["id"], adventure["id"])
        view["can_delete"] = AUTH_STORE.is_adventure_owner(user["id"], adventure["id"])
        view["members"] = AUTH_STORE.member_names(adventure["id"])
        adventure_data.append(view)
    cemetery = []
    for name, character in characters.items():
        if name.casefold() not in owned_name_keys or not character.get("deceduto"):
            continue
        view = character_view(character)
        if not view["avventura_morte"]:
            party_adventures = [
                adventure["titolo"] for adventure in adventures.values()
                if adventure_engine(adventure) == ironsworn_fork.MOTORE_DND
                and any(name.casefold() == character["nome"].casefold() for name in (adventure.get("party") or [adventure.get("eroe", "")]))
            ]
            view["avventura_morte"] = party_adventures[-1] if party_adventures else "Avventura non registrata"
        cemetery.append(view)

    return {
        "user": user,
        "adventures": adventure_data,
        "characters": [
            {**character_view(character), "owned_by_current_user": character["owned_by_current_user"]}
            for character in visible_characters
        ],
        "owned_characters": [
            character_view(character) for name, character in characters.items()
            if name.casefold() in owned_name_keys
        ],
        "my_characters": [character_view(character) for name, character in characters.items()
                          if name.casefold() in owned_name_keys and not character.get("deceduto") and character["pf_attuali"] > 0],
        "cemetery": cemetery,
        "ironsworn_cemetery": [
            ironsworn_character_view(pg)
            for pg in IRONSWORN_DB.elenca(user["id"])
            if pg.get("morto")
        ],
        "ironsworn": {
            "characters": [
                ironsworn_character_view(pg)
                for pg in IRONSWORN_DB.elenca(user["id"])
                if not pg.get("morto")
            ],
            "options": ironsworn_options(),
        },
        "classes": [
            {
                "key": k,
                "nome": v["classe"],
                "livello_max": v["max_liv"],
                "razza": RAZZA_PER_CLASSE_BECMI.get(k, "Umano"),
            }
            for k, v in game.CLASSI_BASE.items()
        ],
        "races": RAZZE_PERSONAGGIO,
        "modules": game.elenca_moduli_pdf(),
        "modules_by_engine": {
            engine: ironsworn_fork.elenca_moduli(engine) for engine in ironsworn_fork.MOTORI
        },
        "additional_rules": regole_aggiuntive.CatalogoRegoleAggiuntive.per_interfaccia(),
        "key_set": bool(key),
        "db": "PostgreSQL remoto" if DATABASE_IS_REMOTE else game.DB_FILE,
    }


class WebHandler(BaseHTTPRequestHandler):
    server_version = "DndScatolaRossa/1.0"

    def session_token(self):
        cookie = SimpleCookie()
        cookie.load(self.headers.get("Cookie", ""))
        morsel = cookie.get("dnd_session")
        return morsel.value if morsel else ""

    def session_cookie(self, token=""):
        max_age = web_auth.SESSION_TTL_SECONDS if token else 0
        secure = "; Secure" if IS_RENDER else ""
        return f"dnd_session={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={max_age}{secure}"

    def require_auth(self):
        try:
            user = AUTH_STORE.get_user(self.session_token())
        except (OSError, ValueError) as exc:
            json_response(self, 500, {"error": str(exc)})
            return None
        if user:
            return user
        json_response(self, 401, {"error": "Accedi per continuare."})
        return None

    def require_admin(self):
        user = self.require_auth()
        if user is None:
            return False
        if user.get("is_admin"):
            return True
        json_response(self, 403, {"error": "Accesso riservato all'amministratore."})
        return False

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/health":
            json_response(self, 200, {"status": "ok"})
            return
        static_files = {
            "/app.webmanifest": ("app.webmanifest", "application/manifest+json"),
            "/service-worker.js": ("service-worker.js", "application/javascript; charset=utf-8"),
            "/javascript/app.js": (os.path.join("javascript", "app.js"), "application/javascript; charset=utf-8"),
            "/imgs/app-icon-192.png": (os.path.join("imgs", "app-icon-192.png"), "image/png"),
            "/imgs/app-icon-512.png": (os.path.join("imgs", "app-icon-512.png"), "image/png"),
            "/imgs/apple-touch-icon.png": (os.path.join("imgs", "apple-touch-icon.png"), "image/png"),
            "/imgs/favicon-32.png": (os.path.join("imgs", "favicon-32.png"), "image/png"),
            "/imgs/app-icon.svg": (os.path.join("imgs", "app-icon.svg"), "image/svg+xml"),
            "/imgs/DnD.webp": (os.path.join("imgs", "DnD.webp"), "image/webp"),
        }
        if path in static_files:
            relative_path, content_type = static_files[path]
            try:
                with open(os.path.join(ROOT, relative_path), "rb") as asset_file:
                    payload = asset_file.read()
            except OSError as exc:
                json_response(self, 500, {"error": f"Impossibile leggere l'asset {path}: {exc}"})
                return
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            cache_control = (
                "no-cache"
                if path in ("service-worker.js", "app.webmanifest", "javascript/app.js")
                else "public, max-age=3600"
            )
            self.send_header("Cache-Control", cache_control)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(payload)
            return
        if path == "/" or path == "/index.html":
            self.send_response(200)
            payload = PAGE.encode("utf-8")
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if path == "/api/session":
            try:
                user = AUTH_STORE.get_user(self.session_token())
            except (OSError, ValueError) as exc:
                json_response(self, 500, {"error": str(exc)})
                return
            json_response(self, 200, {"authenticated": bool(user), "user": user})
            return
        if path == "/api/admin":
            if not self.require_admin():
                return
            try:
                with LOCK:
                    rows = DB.conn.execute("""
                        SELECT a.id, a.titolo,
                            (SELECT m.timestamp FROM messaggi_storia m
                             WHERE m.avventura_id = a.id ORDER BY m.id DESC LIMIT 1) AS ultimo_messaggio
                        FROM avventure a ORDER BY a.id
                    """).fetchall()
                    adventures = [
                        {"id": row["id"], "titolo": row["titolo"],
                         "ultimo_messaggio": str(row["ultimo_messaggio"]) if row["ultimo_messaggio"] is not None else None}
                        for row in rows
                    ]
                json_response(self, 200, {"users": AUTH_STORE.list_users(), "api_key": api_key_status(), "adventures": adventures})
            except (OSError, ValueError) as exc:
                json_response(self, 500, {"error": str(exc)})
            return
        user = self.require_auth()
        if user is None:
            return
        if path == "/api/state":
            json_response(self, 200, build_api_state(user))
            return
        json_response(self, 404, {"error": "Endpoint non trovato"})

    def handle_admin_post(self, path, data):
        if not self.require_admin():
            return
        if path == "/api/admin/users":
            operation = str(data.get("operation", ""))
            username = str(data.get("username", "")).strip()
            if operation == "create":
                AUTH_STORE.add_user(username, data.get("password"))
            elif operation == "update":
                AUTH_STORE.update_password(username, data.get("password"))
            elif operation == "delete":
                AUTH_STORE.delete_user(username)
            else:
                json_response(self, 400, {"error": "Operazione utenti non valida."})
                return
            json_response(self, 200, {"ok": True, "users": AUTH_STORE.list_users()})
            return
        if path == "/api/admin/delete-adventure":
            adventure_id = str(data.get("adventure_id", "")).strip()
            if not adventure_id:
                json_response(self, 400, {"error": "Seleziona un'avventura."})
                return
            with adventure_lock_for(adventure_id):
                with LOCK:
                    if not DB.conn.execute("SELECT 1 FROM avventure WHERE id = ?", (adventure_id,)).fetchone():
                        json_response(self, 404, {"error": "Avventura non trovata."})
                        return
                    DB.elimina_avventura(adventure_id)
                    AUTH_STORE.remove_adventure(adventure_id)
            json_response(self, 200, {"ok": True})
            return
        if path == "/api/admin/cleanup-adventures":
            adventure_ids = list(safe_adventures())
            for adventure_id in adventure_ids:
                with adventure_lock_for(adventure_id):
                    with LOCK:
                        DB.elimina_avventura(adventure_id)
                        AUTH_STORE.remove_adventure(adventure_id)
            json_response(self, 200, {"ok": True, "deleted": len(adventure_ids)})
            return
        if path == "/api/admin/api-key":
            api_key = str(data.get("api_key", "")).strip()
            if len(api_key) > 2048:
                json_response(self, 400, {"error": "La chiave API supera la lunghezza consentita."})
                return
            if api_key:
                if not game.salva_api_key(api_key):
                    json_response(self, 500, {"error": "Impossibile salvare la chiave API sul server."})
                    return
                game.API_KEY_ATTIVA = api_key
            else:
                if os.path.exists(game.KEY_FILE) and not game.elimina_api_key_salvata():
                    json_response(self, 500, {"error": "Impossibile rimuovere la chiave API salvata."})
                    return
                game.API_KEY_ATTIVA = os.environ.get("GEMINI_API_KEY", "").strip()
            json_response(self, 200, {"ok": True, "api_key": api_key_status()})
            return
        json_response(self, 404, {"error": "Endpoint amministrazione non trovato."})

    def do_POST(self):
        path = urlsplit(self.path).path
        try:
            data = body_json(self)

            if path == "/api/login":
                user = AUTH_STORE.authenticate(data.get("username"), data.get("password"))
                if not user:
                    json_response(self, 401, {"error": "Nome utente o password non validi."})
                    return
                token = AUTH_STORE.create_session(user["id"])
                json_response(self, 200, {"ok": True, "user": user}, {"Set-Cookie": self.session_cookie(token)})
                return

            if path == "/api/logout":
                AUTH_STORE.delete_session(self.session_token())
                json_response(self, 200, {"ok": True}, {"Set-Cookie": self.session_cookie()})
                return

            if path == "/api/presence":
                if self.require_auth() is None:
                    return
                if not AUTH_STORE.update_presence(self.session_token()):
                    json_response(self, 401, {"error": "Accedi per continuare."})
                    return
                json_response(self, 200, {"ok": True})
                return

            if path.startswith("/api/admin/"):
                self.handle_admin_post(path, data)
                return

            user = self.require_auth()
            if user is None:
                return

            if path == "/api/export":
                adventure_id = str(data.get("adventure_id", "")).strip()
                command = str(data.get("command", ""))
                export_kind = web_export_kind(command)
                if not adventure_id or not export_kind:
                    json_response(self, 400, {"error": "Comando di esportazione non valido."})
                    return
                if not AUTH_STORE.is_member(user["id"], adventure_id):
                    json_response(self, 403, {"error": "Unisciti all'avventura per scaricare i suoi file."})
                    return
                with adventure_lock_for(adventure_id):
                    with LOCK:
                        adventure = safe_adventures().get(adventure_id)
                        if not adventure:
                            json_response(self, 404, {"error": "Avventura non trovata."})
                            return
                        if adventure_engine(adventure) != ironsworn_fork.MOTORE_DND:
                            json_response(self, 400, {"error": "L'esportazione è disponibile solo per le avventure D&D."})
                            return
                        party = get_party(adventure, safe_characters())
                    filename, content_type, content = create_web_export(export_kind, adventure, party)
                    self.send_response(200)
                    self.send_header("Content-Type", content_type)
                    self.send_header("Content-Length", str(len(content)))
                    self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{url_quote(filename)}")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    self.wfile.write(content)
                return

            if path == "/api/diary":
                adventure_id = str(data.get("adventure_id", "")).strip()
                operation = str(data.get("operation", ""))
                if not adventure_id:
                    json_response(self, 400, {"error": "Avventura non valida."})
                    return
                if not AUTH_STORE.is_member(user["id"], adventure_id):
                    json_response(self, 403, {"error": "Unisciti all'avventura per gestire il diario."})
                    return
                with adventure_lock_for(adventure_id):
                    with LOCK:
                        if operation == "add":
                            note = str(data.get("text", "")).strip()
                            if not note:
                                json_response(self, 400, {"error": "Scrivi il testo dell'annotazione."})
                                return
                            if len(note) > 2000:
                                json_response(self, 400, {"error": "L'annotazione non può superare 2000 caratteri."})
                                return
                            DB.aggiungi_nota(avventura_id=adventure_id, testo_nota=note)
                        elif operation == "delete":
                            raw_note_id = data.get("note_id")
                            if raw_note_id is None:
                                json_response(self, 400, {"error": "Annotazione non valida."})
                                return
                            try:
                                note_id = int(raw_note_id)
                            except (TypeError, ValueError):
                                json_response(self, 400, {"error": "Annotazione non valida."})
                                return
                            if note_id <= 0:
                                json_response(self, 400, {"error": "Annotazione non valida."})
                                return
                            if not DB.elimina_nota(adventure_id, note_id):
                                json_response(self, 404, {"error": "Annotazione non trovata."})
                                return
                        elif operation != "list":
                            json_response(self, 400, {"error": "Operazione diario non valida."})
                            return
                        notes = DB.carica_note_diario(adventure_id)
                json_response(self, 200, {"ok": True, "notes": notes})
                return

            if path == "/api/adventure/rewards":
                adventure_id = str(data.get("adventure_id", "")).strip()
                if not adventure_id:
                    json_response(self, 400, {"error": "Avventura non valida."})
                    return
                with adventure_lock_for(adventure_id):
                    if not AUTH_STORE.is_adventure_owner(user["id"], adventure_id):
                        json_response(self, 403, {"error": "Solo il creatore può consultare le ricompense dell'avventura."})
                        return
                    with LOCK:
                        if not DB.conn.execute("SELECT 1 FROM avventure WHERE id = ?", (adventure_id,)).fetchone():
                            json_response(self, 404, {"error": "Avventura non trovata."})
                            return
                        rows = DB.conn.execute(
                            "SELECT evento_id, tipo, descrizione, cr, quantita FROM ricompense_avventura "
                            "WHERE avventura_id = ? AND stato = 'applicato' ORDER BY evento_id", (adventure_id,)
                        ).fetchall()
                        quotes = DB.conn.execute(
                            "SELECT q.evento_id, q.nome, q.pe, q.mo, q.oggetti FROM quote_ricompense q "
                            "JOIN ricompense_avventura r ON r.avventura_id = q.avventura_id AND r.evento_id = q.evento_id "
                            "WHERE q.avventura_id = ? AND r.stato = 'applicato' ORDER BY q.evento_id, q.nome",
                            (adventure_id,)
                        ).fetchall()
                        rewards = [{"id": row["evento_id"], "tipo": row["tipo"], "descrizione": row["descrizione"],
                                    "gs": row["cr"], "quantita": row["quantita"], "quote": []} for row in rows]
                        by_id = {reward["id"]: reward for reward in rewards}
                        for quote in quotes:
                            by_id[quote["evento_id"]]["quote"].append({
                                "nome": quote["nome"], "pe": quote["pe"], "mo": quote["mo"],
                                "oggetti": json.loads(quote["oggetti"]),
                            })
                json_response(self, 200, {"ok": True, "rewards": rewards})
                return

            if path == "/api/adventure/character-edit":
                adventure_id = str(data.get("adventure_id", "")).strip()
                name = str(data.get("character", "")).strip()
                operation = data.get("operation")
                if operation not in ("load", "save") or not adventure_id or not name:
                    json_response(self, 400, {"error": "Richiesta di modifica non valida."})
                    return
                if not AUTH_STORE.is_adventure_owner(user["id"], adventure_id):
                    json_response(self, 403, {"error": "Solo il creatore può modificare i personaggi dell'avventura."})
                    return
                with LOCK:
                    adventures = safe_adventures()
                    affected_ids = {aid for aid, item in adventures.items() if adventure_engine(item) == ironsworn_fork.MOTORE_DND and any(
                        member.casefold() == name.casefold() for member in (item.get("party") or [item.get("eroe", "")])
                    )}
                affected_ids.add(adventure_id)
                with ExitStack() as locks:
                    for aid in sorted(affected_ids):
                        locks.enter_context(adventure_lock_for(aid))
                    if not AUTH_STORE.is_adventure_owner(user["id"], adventure_id):
                        json_response(self, 403, {"error": "Solo il creatore può modificare i personaggi dell'avventura."})
                        return
                    with LOCK:
                        adventures = safe_adventures()
                        adventure = adventures.get(adventure_id)
                        if not adventure:
                            json_response(self, 404, {"error": "Avventura non trovata."})
                            return
                        if adventure_engine(adventure) != ironsworn_fork.MOTORE_DND:
                            json_response(self, 400, {"error": "La modifica è disponibile solo per le avventure BECMI."})
                            return
                        names = adventure.get("party") or [adventure.get("eroe", "")]
                        canonical = next((item for item in names if item.casefold() == name.casefold()), None)
                        if canonical is None:
                            json_response(self, 404, {"error": "Personaggio non presente nel party."})
                            return
                        hero = safe_characters().get(canonical)
                        if hero is None:
                            json_response(self, 404, {"error": "Personaggio non presente nel party."})
                            return
                        current_ids = {aid for aid, item in adventures.items() if any(
                            member.casefold() == canonical.casefold() for member in (item.get("party") or [item.get("eroe", "")])
                        )}
                        if not current_ids.issubset(affected_ids):
                            json_response(self, 409, {"error": "Il personaggio è stato assegnato a un'altra avventura. Riprova."})
                            return
                        current = editable_character_view(hero)
                        if operation == "save":
                            if data.get("baseline") != current:
                                json_response(self, 409, {"error": "La scheda è cambiata nel frattempo. Chiudi e riaprila prima di salvare."})
                                return
                            changes = data.get("changes")
                            if not isinstance(changes, dict):
                                raise ValueError("Seleziona almeno un campo modificabile valido.")
                            updated = validate_character_edit(hero, changes, adventure)
                            DB.salva_personaggio(updated, permette_zero_pf="morte_5e" in regole_sessione.regole_attive(adventure))
                            if any(field in changes for field in ("pf_attuali", "deceduto")):
                                for aid in current_ids:
                                    related = adventures[aid]
                                    rules = related.setdefault("stato_dungeon", {}).setdefault("stato_regole_deterministiche", {})
                                    rules.setdefault("tiri_salvezza_morte", {}).pop(hero["nome"], None)
                                    DB.salva_metadati_avventura(related)
                            fields = ", ".join(str(field) for field in changes)
                            DB.aggiungi_messaggio(adventure_id, "model", f"[Correzione del creatore: {hero['nome']} — campi aggiornati: {fields}.]")
                            current = editable_character_view(updated)
                json_response(self, 200, {"ok": True, "character": canonical, "values": current})
                return

            if path == "/api/ironsworn/character":
                try:
                    stats = {str(k): int(v) for k, v in dict(data.get("statistiche") or {}).items()}
                    pg = ironsworn_personaggio.crea_personaggio(
                        str(data.get("nome", "")), stats,
                        [str(a) for a in data.get("asset") or []],
                        str(data.get("origine") or "ironlander"),
                    )
                    with LOCK:
                        IRONSWORN_DB.crea(pg, user["id"])
                except (ValueError, KeyError, TypeError) as exc:
                    json_response(self, 400, {"error": str(exc.args[0]) if exc.args else "Dati non validi."})
                    return
                json_response(self, 200, {"ok": True, "character": ironsworn_character_view(pg)})
                return

            if path == "/api/ironsworn/character/delete":
                name = str(data.get("character", "")).strip()
                with LOCK:
                    if IRONSWORN_DB.proprietario(name) != user["id"]:
                        json_response(self, 403, {"error": "Puoi eliminare solo un tuo personaggio."})
                        return

                    avventure = safe_adventures()
                    chiave = name.strip().casefold()
                    avventure_solo_pg = [
                        adventure_id
                        for adventure_id, avventura in avventure.items()
                        if adventure_engine(avventura) == ironsworn_fork.MOTORE_IRONSWORN
                        and [
                            membro.strip().casefold()
                            for membro in (avventura.get("party") or [])
                        ] == [chiave]
                    ]
                    avventure_becmi = [
                        adventure_id
                        for adventure_id, avventura in avventure.items()
                        if adventure_engine(avventura) == ironsworn_fork.MOTORE_DND
                        and any(
                            membro.strip().casefold() == chiave
                            for membro in (avventura.get("party") or [avventura.get("eroe", "")])
                        )
                    ]
                    avventure_becmi_solo_pg = [
                        adventure_id
                        for adventure_id in avventure_becmi
                        if [
                            membro.strip().casefold()
                            for membro in (
                                avventure[adventure_id].get("party")
                                or [avventure[adventure_id].get("eroe", "")]
                            )
                        ] == [chiave]
                    ]

                    if avventure_solo_pg or avventure_becmi_solo_pg:
                        json_response(
                            self,
                            409,
                            {
                                "error": (
                                    "Non puoi eliminare l'ultimo personaggio di un'avventura. "
                                    "Elimina prima l'avventura."
                                )
                            },
                        )
                        return

                    with ExitStack() as locks:
                        for adventure_id in sorted(set(avventure_becmi)):
                            locks.enter_context(adventure_lock_for(adventure_id))
                        IRONSWORN_DB.elimina(name)
                json_response(self, 200, {"ok": True})
                return
            
                name = str(data.get("character", "")).strip()
                with LOCK:
                    if IRONSWORN_DB.proprietario(name) != user["id"]:
                        json_response(self, 403, {"error": "Puoi eliminare solo un tuo personaggio."})
                        return

                    avventure = safe_adventures()
                    chiave = name.strip().casefold()
                    avventure_solo_pg = [
                        adventure_id
                        for adventure_id, avventura in avventure.items()
                        if adventure_engine(avventura) == ironsworn_fork.MOTORE_IRONSWORN
                        and [
                            membro.strip().casefold()
                            for membro in (avventura.get("party") or [])
                        ] == [chiave]
                    ]

                    if avventure_solo_pg:
                        json_response(
                            self,
                            409,
                            {
                                "error": (
                                    "Non puoi eliminare l'ultimo personaggio di un'avventura. "
                                    "Elimina prima l'avventura."
                                )
                            },
                        )
                        return

                    IRONSWORN_DB.elimina(name)
                json_response(self, 200, {"ok": True})
                return

            if path == "/api/character/delete":
                requested_name = str(data.get("character", "")).strip()
                if not requested_name or not AUTH_STORE.owns_character(user["id"], requested_name):
                    json_response(self, 403, {"error": "Puoi eliminare solo un tuo personaggio."})
                    return
                with LOCK:
                    characters = safe_characters()
                    character_name = next((name for name in characters if name.casefold() == requested_name.casefold()), None)
                    adventures = safe_adventures()
                    chiave = requested_name.strip().casefold()
                    affected_ids = [
                        adventure_id for adventure_id, adventure in adventures.items()
                        if adventure_engine(adventure) == ironsworn_fork.MOTORE_DND
                        and any(name.casefold() == requested_name.casefold() for name in (adventure.get("party") or [adventure.get("eroe", "")]))
                    ]
                    avventura_ironsworn_solo = any(
                        adventure_engine(adventure) == ironsworn_fork.MOTORE_IRONSWORN
                        and [membro.strip().casefold() for membro in (adventure.get("party") or [])] == [chiave]
                        for adventure in adventures.values()
                    )

                if avventura_ironsworn_solo:
                    json_response(
                        self,
                        409,
                        {
                            "error": (
                                "Non puoi eliminare l'ultimo personaggio di un'avventura. "
                                "Elimina prima l'avventura."
                            )
                        },
                    )
                    return

                if not character_name:
                    if IRONSWORN_DB.carica(requested_name) is not None:
                        json_response(self, 200, {"ok": True, "character": requested_name})
                        return
                    json_response(self, 404, {"error": "Personaggio non trovato."})
                    return
                with ExitStack() as locks:
                    for adventure_id in sorted(affected_ids):
                        locks.enter_context(adventure_lock_for(adventure_id))
                    with LOCK:
                        adventures = safe_adventures()
                        current_ids = [
                            adventure_id for adventure_id, adventure in adventures.items()
                            if adventure_engine(adventure) == ironsworn_fork.MOTORE_DND
                            and any(name.casefold() == character_name.casefold() for name in (adventure.get("party") or [adventure.get("eroe", "")]))
                        ]
                        if any(adventure_id not in affected_ids for adventure_id in current_ids):
                            json_response(self, 409, {"error": "Il personaggio è stato assegnato a una nuova avventura. Riprova."})
                            return
                        updated_parties = {}
                        for adventure_id in current_ids:
                            adventure = adventures[adventure_id]
                            party_names = adventure.get("party") or [adventure.get("eroe", "")]
                            remaining = [name for name in party_names if name.casefold() != character_name.casefold()]
                            if not remaining:
                                json_response(self, 409, {"error": "Non puoi eliminare l'ultimo personaggio di un'avventura. Elimina prima l'avventura."})
                                return
                            updated_parties[adventure_id] = remaining
                        owned_names = {name.casefold() for name in AUTH_STORE.character_names(user["id"])}
                        owned_names.discard(character_name.casefold())
                        for adventure_id, party_names in updated_parties.items():
                            adventure = adventures[adventure_id]
                            adventure["party"] = party_names
                            adventure["eroe"] = party_names[0]
                            DB.salva_metadati_avventura(adventure)
                            if AUTH_STORE.is_member(user["id"], adventure_id):
                                replacement = next((
                                    name for name in party_names
                                    if name.casefold() in owned_names
                                    and name in characters
                                    and not characters[name].get("deceduto")
                                    and characters[name]["pf_attuali"] > 0
                                ), None)
                                if replacement:
                                    AUTH_STORE.set_member_character(user["id"], adventure_id, replacement)
                                else:
                                    AUTH_STORE.remove_member(user["id"], adventure_id)
                        DB.elimina_personaggio(character_name)
                        AUTH_STORE.release_character(user["id"], character_name)
                json_response(self, 200, {"ok": True, "character": character_name})
                return

            if path == "/api/character":
                name = str(data.get("nome", "")).strip()
                class_key = str(data.get("classe", "1"))
                race = str(data.get("razza", "Umano"))
                alignment = str(data.get("allineamento", "Legale"))
                level = int(data.get("livello", 1))
                if class_key not in game.CLASSI_BASE:
                    json_response(self, 400, {"error": "Seleziona una classe valida."})
                    return
                if race not in RAZZE_PERSONAGGIO:
                    json_response(self, 400, {"error": "Seleziona una razza valida."})
                    return
                razza_classe = RAZZA_PER_CLASSE_BECMI.get(class_key, "Umano")
                if race != razza_classe:
                    json_response(self, 400, {"error": f"La classe {game.CLASSI_BASE[class_key]['classe']} richiede la razza {razza_classe}."})
                    return
                base = game.CLASSI_BASE[class_key]
                if not name:
                    name = f"{base['classe']} {len(safe_characters()) + 1}"
                if len(name) > 60:
                    json_response(self, 400, {"error": "Il nome del personaggio non può superare 60 caratteri."})
                    return
                level = max(1, min(level, base["max_liv"]))
                pf_max = max(1, base["dado_vita"] + game.mod_caratteristica(base["costituzione"]))
                hero = {
                    "nome": name,
                    "classe": base["classe"],
                    "razza": race,
                    "livello": level,
                    "allineamento": alignment,
                    "immortale": False,
                    "deceduto": False,
                    "forza": base["forza"],
                    "intelligenza": base["intelligenza"],
                    "saggezza": base["saggezza"],
                    "destrezza": base["destrezza"],
                    "costituzione": base["costituzione"],
                    "carisma": base["carisma"],
                    "pf_attuali": pf_max,
                    "pf_max": pf_max,
                    "ca": base["ca_base"] - game.mod_caratteristica(base["destrezza"]),
                    "equip": list(base["equip"]),
                    "mo": base["mo"],
                    "pe": base["xp"][level - 1],
                }
                game.sincronizza_statistiche_becmi(hero)
                with LOCK:
                    if name in safe_characters():
                        json_response(self, 409, {"error": "Esiste già un personaggio con questo nome."})
                        return
                    DB.salva_personaggio(hero)
                    AUTH_STORE.claim_character(user["id"], name)
                json_response(self, 200, {"ok": True, "character": character_view(hero)})
                return

            if path == "/api/join":
                adventure_id = str(data.get("adventure_id", ""))
                character_name = str(data.get("character", "")).strip()
                with adventure_lock_for(adventure_id):
                    with LOCK:
                        adventure = safe_adventures().get(adventure_id)
                        characters = safe_characters()
                    if not adventure:
                        json_response(self, 404, {"error": "Avventura non trovata."})
                        return
                    if AUTH_STORE.is_member(user["id"], adventure_id):
                        json_response(self, 409, {"error": "Sei già parte di questa avventura."})
                        return
                    if not AUTH_STORE.is_adventure_owner_online(adventure_id):
                        json_response(self, 409, {"error": "Il creatore dell'avventura non è online. Riprova quando sarà collegato."})
                        return
                    if adventure_engine(adventure) == ironsworn_fork.MOTORE_IRONSWORN:
                        pg = IRONSWORN_DB.carica(character_name)
                        if pg is None or IRONSWORN_DB.proprietario(character_name) != user["id"]:
                            json_response(self, 403, {"error": "Puoi unirti solo con un tuo personaggio Ironsworn."})
                            return
                        if any(name.casefold() == pg["nome"].casefold() for name in adventure.get("party", [])):
                            json_response(self, 409, {"error": "Questo personaggio è già nel party."})
                            return
                        adventure.setdefault("party", []).append(pg["nome"])
                        adventure["eroe"] = adventure["party"][0]
                        with LOCK:
                            DB.salva_metadati_avventura(adventure)
                        AUTH_STORE.add_member(user["id"], adventure_id)
                        AUTH_STORE.set_member_character(user["id"], adventure_id, pg["nome"])
                        json_response(self, 200, {"ok": True, "adventure": adventure_view(adventure, user)})
                        return
                    if not AUTH_STORE.owns_character(user["id"], character_name):
                        json_response(self, 403, {"error": "Puoi unirti solo con un tuo personaggio."})
                        return
                    character = next((name for name in characters if name.lower() == character_name.lower()), None)
                    if not character:
                        json_response(self, 404, {"error": "Personaggio non trovato."})
                        return
                    if characters[character].get("deceduto") or characters[character]["pf_attuali"] <= 0:
                        json_response(self, 403, {"error": "Questo personaggio è nel cimitero e non può unirsi a una sessione."})
                        return
                    if any(name.lower() == character.lower() for name in adventure.get("party", [])):
                        json_response(self, 409, {"error": "Questo personaggio è già nel party."})
                        return
                    adventure.setdefault("party", []).append(character)
                    adventure["eroe"] = adventure["party"][0]
                    with LOCK:
                        DB.salva_metadati_avventura(adventure)
                    AUTH_STORE.add_member(user["id"], adventure_id)
                    AUTH_STORE.set_member_character(user["id"], adventure_id, character)
                json_response(self, 200, {"ok": True, "adventure": adventure_view(adventure, user)})
                return

            if path == "/api/adventure":
                engine = str(data.get("motore") or ironsworn_fork.MOTORE_DND)
                if not ironsworn_fork.motore_valido(engine):
                    json_response(self, 400, {"error": "Motore di gioco sconosciuto."})
                    return
                if not ironsworn_fork.motore_disponibile(engine):
                    json_response(self, 400, {"error": "Il motore selezionato non è ancora giocabile."})
                    return
                if engine == ironsworn_fork.MOTORE_IRONSWORN:
                    status, result = create_ironsworn_adventure(user, data)
                    json_response(self, status, result)
                    return
                title = str(data.get("titolo", "")).strip()
                selected_rules = regole_aggiuntive.CatalogoRegoleAggiuntive.normalizza_selezione(
                    data.get("regole_aggiuntive", [])
                )
                party_names = data.get("party") or []
                party_names = [str(name).strip() for name in party_names if str(name).strip()]
                if not party_names:
                    json_response(self, 400, {"error": "Seleziona almeno un personaggio."})
                    return
                with LOCK:
                    characters = safe_characters()
                owned_names = AUTH_STORE.character_names(user["id"])
                if any(name not in characters or name not in owned_names for name in party_names):
                    json_response(self, 403, {"error": "Puoi avviare un'avventura solo con i tuoi personaggi."})
                    return
                if any(characters[name].get("deceduto") or characters[name]["pf_attuali"] <= 0 for name in party_names):
                    json_response(self, 403, {"error": "Un personaggio nel cimitero non può partecipare a una nuova avventura."})
                    return

                key = api_key_active()
                if not key:
                    json_response(self, 400, {"error": "Chiave Gemini non configurata."})
                    return

                module_name = str(data.get("modulo", "")).strip()
                module_pdf = ""
                module_text = ""
                module_path = ""
                if module_name:
                    module_dir = game.MODULI_DIR if engine == ironsworn_fork.MOTORE_DND else ironsworn_fork.CARTELLE_MODULI[engine]
                    module_path = os.path.join(module_dir, os.path.basename(module_name))
                    if os.path.isfile(module_path):
                        module_pdf = os.path.basename(module_path)
                        module_text, b64 = game.prepara_contenuto_modulo(module_path)
                        if not module_text and b64:
                            module_pdf = os.path.abspath(module_path)
                        elif not module_text:
                            raise ValueError("Il modulo PDF non contiene testo estraibile ed è troppo grande per essere analizzato.")

                if title:
                    adventure_title = title
                elif module_name:
                    adventure_title = os.path.splitext(os.path.basename(module_name))[0].replace("_", " ").replace("-", " ")
                else:
                    adventure_title = game.SCENARI_AVVENTURA["1"][0]

                catalogo = []
                catalogo_avviso = ""
                if module_pdf:
                    catalogo_input = module_text or "Analizza il modulo PDF allegato."
                    catalogo_risposta = game.chiama_gemini(
                        [{"role": "user", "parts": [{"text": catalogo_input}]}], key,
                        ricompense_web.CATALOGO_PROMPT,
                        pdf_path=module_path if not module_text else None,
                        desc_attesa="sta indicizzando le ricompense del modulo",
                    )
                    try:
                        catalogo = ricompense_web.interpreta_catalogo(catalogo_risposta)
                    except ValueError:
                        catalogo_avviso = "Il catalogo delle ricompense del modulo non è stato riconosciuto; gli eventi futuri richiederanno identificazione dal DM."

                scenario_prompt = game.SCENARI_AVVENTURA["1"][1]
                adventure_id = "adv_" + uuid.uuid4().hex[:12]
                adventure = {
                    "id": adventure_id,
                    "titolo": adventure_title,
                    "eroe": party_names[0],
                    "party": party_names,
                    "data": datetime.now().strftime("%d/%m/%Y %H:%M"),
                    "storia": [],
                    "note": "",
                    "modulo_pdf": module_pdf,
                    "modulo_testo": module_text,
                    "stato_dungeon": {
                        "motore": engine,
                        "modalita_gioco": data.get("modalita", "interattiva"),
                        "regole_aggiuntive": selected_rules,
                        "ricompense_versione": 1,
                        "torcia_turni": 6,
                        "torcia_attiva": True,
                        "frequenza_incontri": "raro",
                    },
                }
                with LOCK:
                    party = get_party(adventure, characters)
                prompt = f"Gruppo di avventurieri: {', '.join(party_names)}. {scenario_prompt}"
                mode = adventure["stato_dungeon"]["modalita_gioco"]
                if mode == "classica":
                    prompt += "\n" + "\n".join(
                        batch["testo"] for batch in game.genera_batteria_party(party, adventure)
                    )
                adventure["storia"] = [{"role": "user", "parts": [{"text": prompt}]}]
                response = game.chiama_gemini(
                    adventure["storia"], key,
                    game.costruisci_system_prompt(party, adventure) + LOOT_PROMPT + AMBIENTE_PROMPT,
                    pdf_path=scanned_module_path(adventure),
                    desc_attesa="sta generando la scena iniziale",
                )
                aggiorna_ambiente_web(adventure, response)
                death_saves_enabled = "morte_5e" in regole_sessione.regole_attive(adventure)
                response = applica_risposta_dm(response, party, adventure, death_saves_enabled, allow_rest=False)
                if ricompense_web.MARKER.search(response):
                    response = ricompense_web.MARKER.sub("", response).strip()
                    response += "\n\n[Le ricompense della scena iniziale non sono state applicate: verifica con il DM.]"
                with LOCK:
                    for hero in party:
                        DB.salva_personaggio(hero, permette_zero_pf=death_saves_enabled)
                    DB.salva_metadati_avventura(adventure)
                    with DB.conn:
                        _, scartati = ricompense_web.registra_catalogo(DB.conn, adventure_id, catalogo)
                        response = ricompense_web.applica(DB.conn, adventure, party, response,
                                                         bonus_mo='pe_oro' in selected_rules)
                    if scartati:
                        catalogo_avviso = f"{scartati} voci del catalogo ricompense non sono state riconosciute; sarà necessaria una verifica durante la partita."
                    if catalogo_avviso:
                        response += "\n\n[" + catalogo_avviso + "]"
                    adventure["storia"].append({"role": "model", "parts": [{"text": response}]})
                    DB.aggiungi_messaggio(adventure_id, "user", prompt)
                    DB.aggiungi_messaggio(adventure_id, "model", response)
                    AUTH_STORE.add_member(user["id"], adventure_id)
                    AUTH_STORE.set_member_character(user["id"], adventure_id, party_names[0])
                    AUTH_STORE.add_adventure_owner(user["id"], adventure_id)
                json_response(self, 200, {"ok": True, "adventure": adventure_view(adventure, user)})
                return

            if path == "/api/action":
                adventure_id = str(data.get("adventure_id", ""))
                action = str(data.get("action", "")).strip()
                if not action:
                    json_response(self, 400, {"error": "Inserisci un'azione."})
                    return
                if len(action) > 4000:
                    json_response(self, 400, {"error": "L'azione non può superare 4000 caratteri."})
                    return
                status, result = perform_action(adventure_id, action, user)
                json_response(self, status, result)
                return

            if path == "/api/delete":
                adventure_id = str(data.get("adventure_id", ""))
                with adventure_lock_for(adventure_id):
                    if not AUTH_STORE.is_adventure_owner(user["id"], adventure_id):
                        json_response(self, 403, {"error": "Solo chi ha creato l'avventura può eliminarla."})
                        return
                    with LOCK:
                        DB.elimina_avventura(adventure_id)
                        AUTH_STORE.remove_adventure(adventure_id)
                json_response(self, 200, {"ok": True})
                return

            json_response(self, 404, {"error": "Endpoint non trovato"})
        except (ValueError, TypeError) as exc:
            json_response(self, 400, {"error": str(exc)})
        except Exception as exc:
            json_response(self, 500, {"error": str(exc)})

    def log_message(self, format, *args):
        _ = format, args

PAGE_FILE = os.path.join(ROOT, "templates", "index.html")

with open(PAGE_FILE, "r", encoding="utf-8") as f:
    PAGE = f.read()

def main():
    global PORT, WEB_USERNAME, WEB_PASSWORD
    if len(sys.argv) > 1 and not sys.argv[1].startswith("--"):
        game.API_KEY_ATTIVA = sys.argv[1].strip()
    else:
        game.API_KEY_ATTIVA = api_key_active()

    if bool(WEB_USERNAME) != bool(WEB_PASSWORD):
        raise RuntimeError("WEB_USERNAME e DnD_USER_PASSWORD devono essere impostate entrambe.")
    if not WEB_USERNAME:
        if IS_RENDER:
            raise RuntimeError("Configura WEB_USERNAME e DnD_USER_PASSWORD nelle variabili d'ambiente Render.")
        WEB_USERNAME = input("Nome utente amministratore: ").strip()
        WEB_PASSWORD = getpass.getpass("Password amministratore: ")
    AUTH_STORE.configure_admin(WEB_USERNAME, WEB_PASSWORD)

    server = ThreadingHTTPServer((HOST, PORT), WebHandler)
    url = f"http://{HOST}:{PORT}"
    print(f"Avventure Fantasy web: {url}")
    print("Premi Ctrl+C per fermare il server.")
    if not IS_RENDER:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        DB.chiudi()


if __name__ == "__main__":
    main()
