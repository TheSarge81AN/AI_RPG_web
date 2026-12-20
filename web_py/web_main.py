import getpass
import hashlib
import json
import os
import re
import shlex
import shutil
import sqlite3
import sys
import tempfile
import threading
import traceback
import uuid
import webbrowser
import zipfile
from contextlib import ExitStack
from copy import deepcopy
from datetime import datetime
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import quote as url_quote, urlsplit

from ASIA import correzione, decisioni
from ASIA.moduli import allegato_pdf, carica_modulo
from ASIA.orchestratore import Orchestratore, Turno
import db_backend
import memoria_narrativa
import ai_provider
import dnd_fork as game
from rpg_core import normalizza_testo, normalizza_titolo
from IRONSWORN import ironsworn_db
from IRONSWORN import ironsworn_avventura
from IRONSWORN import ironsworn_dati
from IRONSWORN import ironsworn_dadi
from IRONSWORN import ironsworn_fork
from IRONSWORN import ironsworn_personaggio
from IRONSWORN import ironsworn_mosse
from IRONSWORN import ironsworn_sessione
from IRONSWORN import ironsworn_scelte
from IRONSWORN import ironsworn_tracce
from BECMI import regole_aggiuntive
from BECMI import regole_sessione
from BECMI import ricompense_web
from web_py import web_sicurezza
from web_py import web_auth
from web_py import web_utils
from web_py import web_characters
from web_py import web_actions
from web_py import web_suggestions, web_sponsorship

strip_ansi_codes = web_utils.strip_ansi_codes
json_response = web_utils.json_response
body_json = web_utils.body_json
capture_console = web_utils.capture_console
EDITABLE_CHARACTER_FIELDS = web_characters.EDITABLE_CHARACTER_FIELDS

# Wrapper con firmeza API interna invariata: web_handler continua a chiamare core.
def character_view(character):
    return web_characters.character_view(character, game)

def editable_character_view(hero):
    return web_characters.editable_character_view(hero)

def validate_character_edit(hero, changes, adventure):
    return web_characters.validate_character_edit(hero, changes, adventure, game, regole_sessione)


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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
SPONSORSHIP = web_sponsorship.SponsorshipStore(DB.conn, os.path.join(ROOT, "imgs", "qrcode-paypal.webp"))
AUTH_STORE = web_auth.WebAuthStore(game.DB_FILE, USERS_FILE, WEB_USERNAME, WEB_PASSWORD)
LOCK = threading.Lock()
ADVENTURE_LOCKS_LOCK = threading.Lock()
ADVENTURE_LOCKS = {}
RAZZE_PERSONAGGIO = ("Umano", "Elfo", "Nano", "Halfling")
RAZZA_PER_CLASSE_BECMI = {"2": "Elfo", "3": "Nano", "7": "Halfling"}
game.migra_json_in_sqlite(DB)


AI = ai_provider.ProviderStore(DB.conn, game)


def api_key_active():
    return AI.current()


def api_key_status():
    return AI.status()


orchestratore = Orchestratore({
    ironsworn_fork.MOTORE_DND: lambda avventura, party: game.costruisci_system_prompt(party, avventura),
    ironsworn_fork.MOTORE_IRONSWORN: ironsworn_avventura.prompt_sistema,
})


def adventure_lock_for(adventure_id):
    with ADVENTURE_LOCKS_LOCK:
        return ADVENTURE_LOCKS.setdefault(adventure_id, threading.Lock())


def ironsworn_character_adventure_ids(name):
    key = name.casefold()
    return {
        aid for aid, adventure in safe_adventures(storie_visibili=set(), note_visibili=set()).items()
        if adventure_engine(adventure) == ironsworn_fork.MOTORE_IRONSWORN
        and any(member.casefold() == key for member in adventure["party"])
    }



def safe_adventures(*, storie_visibili=None, note_visibili=None, avventura_id=None):
    adventures = DB.carica_tutte_avventure(
        storie_visibili=storie_visibili, note_visibili=note_visibili, avventura_id=avventura_id,
    )
    for adventure in adventures.values():
        if adventure_engine(adventure) != ironsworn_fork.MOTORE_DND:
            continue
        for message in adventure.get("storia", []):
            if message["role"] == "model":
                for part in message["parts"]:
                    part["text"] = ricompense_web.pulisci_narrazione(part["text"])
    return adventures


DUPLICATE_ADVENTURE_ERROR = {
    "error": "Esiste già un'avventura con questo titolo e gli stessi personaggi."
}


def has_duplicate_adventure(title, party_names, engine):
    """Confronta le avventure salvate. Da chiamare con LOCK acquisito."""
    title_key = normalizza_titolo(title) or normalizza_testo(title).casefold()
    party_key = {name.strip().casefold() for name in party_names}
    rows = DB.conn.execute(
        "SELECT titolo, eroe_nome, party_json, stato_dungeon_json FROM avventure"
    ).fetchall()
    for row in rows:
        saved_title = row["titolo"]
        if (normalizza_titolo(saved_title) or normalizza_testo(saved_title).casefold()) != title_key:
            continue
        try:
            dungeon = json.loads(row["stato_dungeon_json"] or "{}")
        except ValueError:
            dungeon = {}
        if adventure_engine({"stato_dungeon": dungeon or {}}) != engine:
            continue
        try:
            saved_party = json.loads(row["party_json"] or "[]")
        except ValueError:
            saved_party = []
        if {name.strip().casefold() for name in (saved_party or [row["eroe_nome"]])} == party_key:
            return True
    return False


def safe_characters():
    return DB.carica_tutti_personaggi()




EDITABLE_CHARACTER_FIELDS = (
    "livello", "allineamento", "forza", "intelligenza", "saggezza", "destrezza",
    "costituzione", "carisma", "pf_attuali", "pf_max", "ca", "mo", "pe",
    "deceduto", "equip", "incantesimi_appresi", "incantesimi_memorizzati", "slot_usati",
)


def ironsworn_character_view(pg):
    return web_characters.ironsworn_character_view(pg, ironsworn_personaggio)


def adventure_engine(adventure):
    return web_characters.adventure_engine(adventure)


def ironsworn_party(adventure):
    return web_characters.ironsworn_party(adventure, IRONSWORN_DB)


def ironsworn_options():
    return web_characters.ironsworn_options(ironsworn_personaggio, ironsworn_dati)






def adventure_view(adventure, user, *, party_ironsworn=None, proprietari_ironsworn=None):
    return web_characters.adventure_view(
        adventure, user, game, ironsworn_fork, IRONSWORN_DB, ironsworn_personaggio,
        party_ironsworn=party_ironsworn, proprietari_ironsworn=proprietari_ironsworn,
    )


def get_party(adventure, characters):
    return web_characters.get_party(adventure, characters, game, DB)


































def ironsworn_narrate(adventure, party, key, text, turno, *, user_saved=False,
                      esito_prompt=""):
    """Registra l'azione, narra l'esito e salva gli oggetti effettivamente assegnati."""
    allegato_pdf(adventure, key)
    suggest = turno is not Turno.DOMANDA
    if text is not None:
        adventure["storia"].append({"role": "user", "parts": [{"text": text}]})
    if suggest and text is not None and not user_saved:
        with LOCK:
            DB.aggiungi_messaggio(adventure["id"], "user", text)

    living_names = {pg["nome"].casefold(): pg["nome"] for pg in party if not pg.get("morto")}
    inventory_prompt = ""
    if suggest:
        inventories = {pg["nome"]: pg.get("inventario", []) for pg in party if not pg.get("morto")}
        inventory_prompt = (
            "\nINVENTARI ATTUALI DEI PERSONAGGI (dati): "
            + json.dumps(inventories, ensure_ascii=False)
            + "\nPer ogni oggetto effettivamente assegnato o raccolto nella scena, aggiungi una riga "
            "[ESITO DM: OGGETTO|NomeEsatto|oggetto] con il destinatario vivo del gruppo. "
            "Usa il nome breve dell'oggetto. Non registrare oggetti soltanto avvistati, proposti, "
            "usati o già posseduti. Se il destinatario o l'acquisizione sono incerti, chiedi conferma.\n"
        )
        if turno is Turno.INIZIO:
            inventory_prompt += (
                "Nella scena iniziale registra anche gli oggetti che assegni esplicitamente come dotazione "
                "iniziale; rispetta la dotazione già presente e i vantaggi scelti.\n"
            )

    stato = adventure["stato_dungeon"]
    pending = stato.get("ironsworn", {}).get("narrazione_in_sospeso", {})
    actor = pending.get("attore")
    if suggest and actor and not (pending.get("arrivo") or pending.get("mancato_arrivo")):
        inventory_prompt += decisioni.istruzioni(stato, actor)
    response = orchestratore.esegui(
        game.chiama_gemini, adventure, party, key, turno,
        inventory_prompt + (web_suggestions.IRONSWORN_PROMPT if suggest else "") + esito_prompt,
    )
    objects = {}
    if suggest:
        session = stato["ironsworn"]
        session.pop("decisione_asia", None)
        visible, action = web_suggestions.separate(response, True)
        if actor and not (pending.get("arrivo") or pending.get("mancato_arrivo")):
            ultima = adventure["storia"][-1]["parts"][0]["text"]
            scelta = decisioni.scegli(stato, actor, action, ultima)
            if scelta:
                session["decisione_asia"] = {"riga": len(adventure["storia"]) + 1, "attore": actor,
                                             "id": scelta["id"], "tacche": scelta["tacche"]}
        if action and action.startswith("/completa "):
            response = visible
        for marker in web_actions.LOOT_OBJECT_MARKER.finditer(response):
            name, item = (part.strip() for part in marker.groups())
            if name.casefold() in living_names and item:
                objects.setdefault(living_names[name.casefold()], []).append(item)
    else:
        response, _ = web_suggestions.separate(response, True)
    response = web_actions.LOOT_MARKER.sub("", response).strip()
    response = re.sub(r"(?im)^[ \t]*(?:\*\*)?Traccia creata(?:\*\*)?:[^\n]*\n?", "", response).strip()

    if not response:
        raise ValueError("Il DM non ha restituito una narrazione.")
    with LOCK, DB.conn:
        for name, items in objects.items():
            current = IRONSWORN_DB.carica(name)
            if current is None or current.get("morto"):
                continue
            inventory = current.setdefault("inventario", [])
            existing = {item.strip().casefold() for item in inventory}
            for item in items:
                if item.casefold() not in existing and len(inventory) < 100:
                    inventory.append(item)
                    existing.add(item.casefold())
            IRONSWORN_DB.salva(current, commit=False)
        if suggest:
            ironsworn_avventura.stato_avventura(adventure).pop("narrazione_in_sospeso", None)
        elif not user_saved:
            DB.aggiungi_messaggio(adventure["id"], "user", text, commit=False)
        DB.aggiungi_messaggio(adventure["id"], "model", response, commit=False)
        DB.salva_metadati_avventura(adventure, commit=False)
    adventure["storia"].append({"role": "model", "parts": [{"text": response}]})


def narra_esito_registrato(adventure, party, key, message=None):
    pending = ironsworn_avventura.stato_avventura(adventure)["narrazione_in_sospeso"]
    try:
        turno = Turno.RIPRESA if message is None else Turno.ESITO
        if pending.get("azione"):
            turno = Turno.AZIONE
        ironsworn_narrate(adventure, party, key, message, turno,
                          user_saved=True, esito_prompt=pending["istruzioni"])
    except Exception as exc:
        # I messaggi delle eccezioni possono contenere segreti di gioco o del provider.
        causa = exc.__cause__ if exc.__cause__ and exc.__cause__.__traceback__ else exc
        origine = traceback.extract_tb(causa.__traceback__)[-1]
        web_actions.LOGGER.warning("ASIA interruzione avventura=%s riga=%s ripresa=%s causa=%s origine=%s:%d",
                                   adventure["id"], pending["riga"], message is None, type(causa).__name__,
                                   origine.name, origine.lineno)
        if isinstance(exc, memoria_narrativa.Contradiction):
            return "La scena contraddice la memoria. ASIA ha scartato le risposte incoerenti."
        if isinstance(exc, memoria_narrativa.MemoriaPiena):
            return "La memoria della partita è piena."
        if isinstance(exc, memoria_narrativa.ScenaVuota):
            return "Il DM ha restituito una scena vuota."
        if isinstance(exc, TimeoutError):
            return "Il DM non ha risposto in tempo."
        return "Non è stato possibile completare la narrazione."
    return None


def narra_azione_ironsworn(adventure, party, key, user, actor, message):
    allegato_pdf(adventure, key)
    session = ironsworn_avventura.stato_avventura(adventure)
    session["narrazione_in_sospeso"] = {
        "attore": actor, "riga": len(adventure["storia"]) + 1, "azione": True, "istruzioni": "",
    }
    with LOCK, DB.conn:
        DB.aggiungi_messaggio(adventure["id"], "user", message, commit=False)
        DB.salva_metadati_avventura(adventure, commit=False)
    error = narra_esito_registrato(adventure, party, key, message)
    return 200, {"ok": True, "adventure": adventure_view(adventure, user),
                 "track_actor": actor, "narration_missing": bool(error), "narration_error": error}


def perform_ironsworn_action(
    adventure, action, user, selected_actor="", group=False, manual_roll=None, suggestion_id=None, *,
    reject_suggestion=False,
):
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
    is_manual = ironsworn_avventura.modalita_dadi(adventure) == "interattiva"
    if manual_roll is not None and not is_manual:
        return 409, {"error": "La modalità di lancio è cambiata. Ripeti il comando."}
    if manual_roll is not None and command in ironsworn_avventura.COMANDI_DM:
        return 400, {"error": "Questo comando non richiede un tiro manuale."}
    question = action.strip()[len(command) + 1:].strip() if command else ""
    if command == "correggi" or (command in ironsworn_avventura.COMANDI_DM and correzione.RICHIESTA.search(question)):
        if manual_roll is not None or suggestion_id is not None:
            raise ValueError("Invia la rettifica separatamente.")
        if not AUTH_STORE.is_adventure_owner(user["id"], adventure_id):
            return 403, {"error": "Solo il creatore dell’avventura può confermare una rettifica."}
        target = selected_actor or AUTH_STORE.member_character(user["id"], adventure_id)
        if not target and len(names) == 1:
            target = names[0]
        pg = next((p for p in party if p["nome"] == target and not p.get("morto")), None)
        if not pg:
            raise ValueError("Seleziona il personaggio da correggere.")
        return 200, {"ok": True, "correction": correzione.proposta(adventure, pg, question)}
    ironsworn_personaggio.condividi_provviste(party)
    if command in ironsworn_avventura.COMANDI_DM:
        if ironsworn_avventura.stato_avventura(adventure).get("narrazione_in_sospeso"):
            return 409, {"error": "Riprendi la narrazione con /riprendi prima di chiedere al DM."}
        if not question:
            return 400, {"error": "Scrivi una domanda dopo /dm o /info."}
        key = api_key_active()
        if not key:
            return 400, {"error": "Chiave del provider IA non configurata."}
        ironsworn_narrate(
            adventure, party, key,
            f"[Domanda fuori gioco - {user['username']}] {question}\n(Rispondi direttamente, senza far avanzare la scena.)",
            Turno.DOMANDA,
        )
        return 200, {"ok": True, "adventure": adventure_view(adventure, user)}

    requested, action = ironsworn_avventura.separa_attore(action, names)
    command = ironsworn_avventura.tipo_comando(action)
    narration = ""
    prefix, newline, last_line = action.rpartition("\n")
    if (command is None and newline and ironsworn_avventura.tipo_comando(last_line) == "giuramento"
            and not any(line.lstrip().startswith("/") for line in prefix.splitlines())):
        narration, action = prefix.strip(), last_line.strip()
        command = "giuramento"
    session = ironsworn_avventura.stato_avventura(adventure)
    if session.get("narrazione_in_sospeso") and command not in (
        "riprendi", "mosse", "scheda", "tracce", "inventario", "zaino", "help", "aiuto",
    ):
        return 409, {"error": "Riprendi la narrazione con /riprendi prima di continuare."}
    if command in (None, "modalita") and (pending_roll := next(
        (roll for roll in session["tiro_in_sospeso"].values() if "comando" in roll), None
    )):
        resume_command = ironsworn_sessione.comando_tiro_in_attesa(pending_roll)
        return 409, {"error": f"Risolvi il tiro in sospeso con /{resume_command} prima di continuare."}
    if command in (None, "modalita") and session["costo_pericolo_in_sospeso"]:
        pending_choice = next(iter(session["costo_pericolo_in_sospeso"].values()))
        resume_command = ironsworn_sessione.comando_scelta_mossa(pending_choice)
        return 409, {"error": f"Risolvi la scelta della mossa con /{resume_command} prima di continuare."}
    if group and not requested and not selected_actor and not action.startswith("/"):
        if manual_roll is not None:
            return 400, {"error": "Questo comando non richiede un tiro manuale."}
        if not alive_owned:
            return 403, cemetery_error if owned else not_yours_error
        key = api_key_active()
        if not key:
            return 400, {"error": "Chiave del provider IA non configurata."}
        group_names = ", ".join(name for name in names if name in alive_owned)
        actor = next(name for name in names if name in alive_owned)
        return narra_azione_ironsworn(adventure, party, key, user, actor, web_actions.group_action_message(action, group_names))
    requested = requested or selected_actor
    actor = requested or AUTH_STORE.member_character(user["id"], adventure_id)
    actor = next((name for name in names if actor and name.casefold() == actor.casefold()), None)

    if actor is None or actor not in alive_owned:
        if requested:
            return 403, cemetery_error if actor in owned else not_yours_error
        actor = next((name for name in names if name in alive_owned), None)
        if actor is None:
            return 403, cemetery_error if owned else not_yours_error
    command = ironsworn_avventura.tipo_comando(action)
    choice_commands = ironsworn_sessione.COMANDI_SCELTA_MOSSA
    if manual_roll is not None and command not in ("mossa", "danno", "stress", "giuramento", "completa", "oracolo", "si", "slancio", "ritiroarciere", "esitogiuramento", *choice_commands):
        return 400, {"error": "Questo comando non richiede un tiro manuale."}
    if command == "mosse":
        pg = next(pg for pg in party if pg["nome"] == actor)
        return 200, {"ok": True, "slash": True, "track_actor": actor,
                     "moves": ironsworn_mosse.menu_mosse(pg, session.get("iniziativa", {}).get(actor))}
    if command == "riprendi":
        last = adventure["storia"][-1] if adventure["storia"] else None
        text = last["parts"][0]["text"] if last and last["role"] == "user" else ""
        pending = session.get("narrazione_in_sospeso") or {}
        if (pending.get("attore") != actor or pending.get("riga") != len(adventure["storia"])
                or action.strip().casefold() != "/riprendi"
                or not text.startswith((f"[{actor}] ", "[Gruppo] "))
                or (not pending.get("azione") and "\n[ESITO DEL MOTORE]\n" not in text)):
            return 409, {"error": "Nessun esito in attesa di narrazione per questo personaggio."}
        key = api_key_active()
        if not key:
            return 400, {"error": "Chiave del provider IA non configurata."}
        error = narra_esito_registrato(adventure, party, key)
        return 200, {"ok": True, "adventure": adventure_view(adventure, user), "track_actor": actor,
                     "narration_resumed": not error, "narration_missing": bool(error), "narration_error": error}
    track_confirmation = suggestion_id is not None and command in ("traccia", "segna")
    if track_confirmation and command == "segna":
        tracks = ironsworn_avventura.stato_avventura(adventure)["tracce"]
        track = ironsworn_tracce.trova_traccia(tracks, action.split()[1])
        if track["tipo"] == "voto" and track.get("proprietario") not in ("", None, actor):
            return 403, {"error": "Seleziona il personaggio che ha fatto il giuramento."}
    if reject_suggestion:
        if command == "segna":
            summary = "Proposta di avanzamento rifiutata. Progresso attuale: " + ironsworn_tracce.descrivi(
                track, mostra_id=False,
            )
        else:
            summary = "Proposta di nuova traccia rifiutata."
        with LOCK:
            DB.aggiungi_messaggio(adventure_id, "model", summary)
        return 200, {"ok": True, "suggestion_rejected": True, "output": summary}
    if command == "modalita":
        mode = action.split(maxsplit=1)[-1].lower()
        if mode not in ("interattiva", "classica"):
            return 400, {"error": "Usa /modalita interattiva oppure /modalita classica."}
        with LOCK:
            adventure["stato_dungeon"]["modalita_tiri_ironsworn"] = mode
            DB.salva_metadati_avventura(adventure)
        text = "Tiri manuali del giocatore." if mode == "interattiva" else "Tiri automatici del motore."
        return 200, {"ok": True, "slash": True, "output": text, "adventure": adventure_view(adventure, user)}
    pending = ironsworn_sessione.tiro_in_attesa(session, actor)
    resumed_archer = bool(pending and pending.get("fase") == "slancio_arciere")
    original_action = action
    if command in ("slancio", "ritiroarciere") and pending and len(action.split()) > 1:
        original_action = pending["comando"]
        narration = pending.get("narrazione_giuramento", "")
    pending_choice = ironsworn_sessione.scelta_mossa_in_attesa(session, actor)
    resumed_choice = pending_choice
    if (pending_choice and ironsworn_avventura.tipo_comando(original_action) in choice_commands
            and len(original_action.split()) > 1):
        original_action = pending_choice["comando"]
        narration = pending_choice.get("narrazione_giuramento", narration)
    original_command = ironsworn_avventura.tipo_comando(original_action)
    narrative = (original_command is None or original_command == "esitogiuramento"
                 or original_command in ironsworn_avventura.COMANDI_NARRATIVI)
    track = None
    if command == "completa":
        parts = shlex.split(action)
        if len(parts) > 1:
            track = ironsworn_tracce.trova_traccia(session["tracce"], parts[1])
            if (track and track["tipo"] == "voto" and track.get("proprietario") not in ("", None, actor)):
                return 403, {"error": "Seleziona il personaggio che ha fatto il giuramento."}
            if track and (track.get("completata") or ironsworn_sessione.voto_in_attesa(track)):
                narrative = False
    key = api_key_active() if narrative else None
    if narrative and not key and original_command not in ("danno", "stress", "prezzo"):
        return 400, {"error": "Chiave del provider IA non configurata."}
    if key and command is not None:
        allegato_pdf(adventure, key)
    if command is None:
        AUTH_STORE.set_member_character(user["id"], adventure_id, actor)
        return narra_azione_ironsworn(adventure, party, key, user, actor, f"[{actor}] {action}")

    actor_pg = next(pg for pg in party if pg["nome"] == actor)
    other_sheets = {pg["nome"]: deepcopy(pg) for pg in party if pg is not actor_pg}
    values = manual_roll["values"] if manual_roll is not None else []
    rng = ironsworn_dadi.DadiManuali(values) if is_manual else None
    roll_id = None
    if rng is not None:
        story = adventure["storia"]
        snapshot = [adventure_id, user["id"], actor_pg, action, narration, adventure["stato_dungeon"], len(story), story[-1:]]
        roll_id = hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()
        if manual_roll is not None and manual_roll["id"] != roll_id:
            return 409, {"error": "La partita è cambiata o il tiro è già stato registrato. Ripeti il comando."}
    try:
        output = ironsworn_avventura.esegui(adventure, party, actor, action, rng)
    except ironsworn_dadi.DadiRichiesti as exc:
        required = {"id": roll_id, "faces": exc.facce, "actor": actor}
        if command == "ritiroarciere":
            required["positions"] = ironsworn_dadi.indici_ritiro(int(action.split()[1]))
        return 200, {"ok": True, "roll_required": required}
    if rng is not None and rng.usati != len(values):
        return 400, {"error": "Il comando ha ricevuto più dadi del previsto."}
    viaggio = {}
    if command == "completa" and narrative:
        viaggio = decisioni.esito_viaggio(adventure["stato_dungeon"], track)
    elif resumed_choice and original_command == "completa":
        viaggio = resumed_choice.get("esito_viaggio", {})
    if resumed_choice and resumed_choice.get("gruppo") and any(
        name != actor and choice.get("gruppo") == resumed_choice["gruppo"]
        for name, choice in session["costo_pericolo_in_sospeso"].items()
    ):
        narrative = False
    changed_sheets = [pg for pg in party if pg is actor_pg or
                      (pg["nome"] in other_sheets and pg != other_sheets[pg["nome"]])]
    if command in ("mossa", "danno", "stress", "prezzo", "completa", "giuramento", "slancio", "ritiroarciere", "esitogiuramento", *choice_commands):
        pending = ironsworn_sessione.tiro_in_attesa(session, actor)
        if pending:
            if narration:
                pending["narrazione_giuramento"] = narration
            with LOCK:
                DB.salva_metadati_avventura(adventure)
            if ironsworn_sessione.comando_tiro_in_attesa(pending) == "ritiroarciere":
                return 200, {
                    "ok": True, "output": output, "track_actor": actor,
                    "reroll_choice": {"id": pending["id"], "dice": pending["dadi"]},
                }
            return 200, {
                "ok": True, "output": output, "momentum_choice": pending["id"], "track_actor": actor,
            }
        pending_choice = ironsworn_sessione.scelta_mossa_in_attesa(session, actor)
        if pending_choice:
            if viaggio:
                pending_choice["esito_viaggio"] = viaggio
            if narration:
                pending_choice["narrazione_giuramento"] = narration
            if command not in choice_commands or len(shlex.split(action)) > 1:
                with LOCK, DB.conn:
                    for pg in changed_sheets:
                        IRONSWORN_DB.salva(pg, commit=False)
                    DB.salva_metadati_avventura(adventure, commit=False)
            resume_command = ironsworn_sessione.comando_scelta_mossa(pending_choice)
            title = ("Scegli il costo di «Affronta un Pericolo»" if resume_command == "costopericolo"
                     else f"Scelta di «{ironsworn_dati.nome_mossa(pending_choice['mossa'])}»")
            if pending_choice.get("flusso"):
                options = [{"value": voce.chiave, "label": voce.etichetta, "field": voce.campo}
                           for voce in ironsworn_scelte.opzioni(session, actor_pg, pending_choice)]
            else:
                options = [{"value": value, "label": label}
                           for value, label in ironsworn_sessione.opzioni_scelta_mossa(pending_choice, actor_pg).items()]
            summary = pending_choice["riepilogo"]
            return 200, {
                "ok": True, "slash": True, "output": summary, "track_actor": actor,
                "danger_choice": {
                    "id": pending_choice["id"], "summary": summary, "options": options,
                    "command": f"/{resume_command}", "title": title,
                },
            }
    AUTH_STORE.set_member_character(user["id"], adventure_id, actor)
    description = ironsworn_tracce.descrivi_azione(original_action, session["tracce"])
    declaration = f"{narration}\n{description}" if narration else description
    message = f"[{actor}] {declaration}\n[ESITO DEL MOTORE]\n{web_sicurezza.proteggi_esito_motore(output)}"
    esito_prompt = ""
    if command == "completa" and track and ironsworn_sessione.voto_in_attesa(track):
        esito_prompt = "\nNarra la complicazione senza decidere al posto del giocatore se rinnovare il giuramento o rinunciare."
    if command == "sceltacombattimento":
        esito_prompt = "\nNarra l'esito rispettando la scelta di combattimento già fatta dal giocatore."
    if command == "sceltasoggiorno":
        esito_prompt = "\nNarra il soggiorno rispettando la scelta già fatta e gli effetti registrati sulla scheda."
    if command == "sceltamossa":
        esito_prompt = "\nNarra la scelta già confermata e gli effetti registrati. Non chiedere di scegliere di nuovo."
    if viaggio.get("arrivo"):
        esito_prompt += "\nArrivo confermato dal motore a " + viaggio["arrivo"] + ". Narra l’arrivo e rispetta la posizione già aggiornata."
    elif viaggio.get("mancato_arrivo"):
        esito_prompt += "\nViaggio fallito. Non narrare né registrare l’arrivo a " + viaggio["mancato_arrivo"] + "."
    if narrative and key:
        session["narrazione_in_sospeso"] = {
            **viaggio,
            "attore": actor, "riga": len(adventure["storia"]) + 1, "istruzioni": esito_prompt,
        }
    user_saved = narrative and (bool(key) or bool(values) or command in ("danno", "stress", "slancio", "ritiroarciere", "esitogiuramento", *choice_commands))
    with LOCK, DB.conn:
        if values:
            adventure["stato_dungeon"]["ultimo_tiro_manuale"] = roll_id
        for pg in changed_sheets:
            IRONSWORN_DB.salva(pg, commit=False)
        DB.salva_metadati_avventura(adventure, commit=False)
        if user_saved:
            DB.aggiungi_messaggio(adventure_id, "user", message, commit=False)
        if track_confirmation:
            DB.aggiungi_messaggio(adventure_id, "model", output, commit=False)
    if track_confirmation:
        adventure["storia"].append({"role": "model", "parts": [{"text": output}]})
    narration_error = narrative and key and narra_esito_registrato(adventure, party, key, message)
    result = {
        "ok": True, "output": output, "slash": True, "show_output": original_command != "mossa",
        "adventure": adventure_view(adventure, user),
    }
    if narration_error:
        result.update(narration_missing=True, narration_error=narration_error, track_actor=actor)
    if command in ("sceltamossa", "sceltacombattimento", "ritiroarciere") or (command == "slancio" and resumed_archer) or (
        command in (*choice_commands, "slancio") and resumed_choice and resumed_choice.get("flusso")
    ):
        result["choice_resolved"] = True
    if command == "scheda":
        result["sheet_actor"] = actor
    if command in ("traccia", "tracce", "segna") or (track and ironsworn_sessione.voto_in_attesa(track)):
        tracks = ironsworn_avventura.stato_avventura(adventure)["tracce"]
        if command == "completa":
            tracks = [track]
        elif command == "traccia":
            tracks = tracks[-1:]
        elif command == "segna":
            tracks = [ironsworn_tracce.trova_traccia(tracks, shlex.split(action)[1])]
            result["progress_marked"] = True
        result["progress_tracks"] = []
        for track in tracks:
            vow_pending = ironsworn_sessione.voto_in_attesa(track)
            can_edit = not vow_pending and not track["completata"] and (
                track["tipo"] != "voto" or track.get("proprietario") in ("", None, actor)
            )
            result["progress_tracks"].append({
                "id": track["id"], "name": track["nome"], "kind": track["tipo"],
                "kind_label": ironsworn_tracce.nome_tipo(track["tipo"]),
                "rank": ironsworn_tracce.RANGHI[track["rango"]][0],
                "progress": ironsworn_tracce.caselle_piene(track),
                "completed": track["completata"] and not vow_pending,
                "abandoned": track.get("decisione_fallimento") == "rinuncia",
                "vow_pending": vow_pending,
                "vow_choice": track.get("evento_completamento")
                if vow_pending and track.get("proprietario") in ("", None, actor) else None,
                "can_mark": can_edit and track["tacche"] < ironsworn_tracce.TACCHE_TRACCIA,
                "can_complete": can_edit and track["tipo"] in ironsworn_tracce.MOSSE_CHIUSURA and (
                    track["tipo"] != "combattimento" or ironsworn_sessione.puo_finire_lotta(session, actor)
                ),
            })
        result["track_actor"] = actor
        result["track_title"] = {
            "traccia": "Traccia creata", "tracce": "Tracce di progresso", "segna": "Progresso aggiornato",
            "completa": "Giuramento fallito",
        }[command]
    return 200, result


def create_ironsworn_adventure(user, data, adventure_id=None):
    mode = data.get("modalita", "classica")
    if mode not in ("interattiva", "classica"):
        return 400, {"error": "Modalità di lancio non valida."}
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
    ironsworn_personaggio.condividi_provviste(party)
    key = api_key_active()
    if not key:
        return 400, {"error": "Chiave del provider IA non configurata."}

    module_name = str(data.get("modulo", "")).strip()
    from_oracle = module_name == ironsworn_avventura.INIZIO_ORACOLO
    if from_oracle:
        module_name = ""
    module_pdf, module_text = carica_modulo(
        ironsworn_fork.CARTELLE_MODULI[ironsworn_fork.MOTORE_IRONSWORN], module_name,
        game.prepara_contenuto_modulo, key,
    )
    title = str(data.get("titolo", "")).strip()
    if not title:
        title = (
            os.path.splitext(os.path.basename(module_name))[0].replace("_", " ").replace("-", " ")
            if module_name else (ironsworn_avventura.TITOLO_ORACOLO if from_oracle
                                 else ironsworn_avventura.SCENARIO_PREDEFINITO[0])
        )
    adventure = {
        "id": adventure_id or "adv_" + uuid.uuid4().hex[:12],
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
            "modalita_tiri_ironsworn": mode,
            "regole_aggiuntive": [],
        },
    }
    ironsworn_avventura.stato_avventura(adventure)
    with LOCK:
        if has_duplicate_adventure(title, adventure["party"], ironsworn_fork.MOTORE_IRONSWORN):
            return 409, DUPLICATE_ADVENTURE_ERROR
        DB.salva_metadati_avventura(adventure)
        AUTH_STORE.add_member(user["id"], adventure["id"], started=False)
        AUTH_STORE.set_member_character(user["id"], adventure["id"], party[0]["nome"])
        AUTH_STORE.add_adventure_owner(user["id"], adventure["id"])
    try:
        if from_oracle:
            prompt = ironsworn_avventura.prompt_da_oracolo(party, ironsworn_avventura.genera_spunto())
        else:
            prompt = ironsworn_avventura.prompt_iniziale(party, title if module_name or data.get("titolo") else None)
        ironsworn_narrate(adventure, party, key, prompt, Turno.INIZIO)
    except Exception:
        with LOCK:
            DB.elimina_avventura(adventure["id"])
            AUTH_STORE.remove_adventure(adventure["id"])
        raise
    AUTH_STORE.mark_first_adventure_started(user["id"])
    return 200, {"ok": True, "adventure": adventure_view(adventure, user)}





# Configurazione delle dipendenze condivise per web_actions.
web_actions.configure(
    ROOT=ROOT, game=game, regole_sessione=regole_sessione, DB=DB, LOCK=LOCK,
    capture_console=capture_console, AUTH_STORE=AUTH_STORE,
    adventure_lock_for=adventure_lock_for, safe_adventures=safe_adventures,
    safe_characters=safe_characters, api_key_active=api_key_active,
    orchestratore=orchestratore, adventure_engine=adventure_engine,
    adventure_view=adventure_view, get_party=get_party,
    perform_ironsworn_action=perform_ironsworn_action, ironsworn_fork=ironsworn_fork,
    ricompense_web=ricompense_web,
)

# Alias mantenuti per compatibilità con web_handler e altri chiamanti del core.
REST_MARKER = web_actions.REST_MARKER
REST_PROMPT = web_actions.REST_PROMPT
AMBIENTE_PROMPT = web_actions.AMBIENTE_PROMPT
LOOT_MARKER = web_actions.LOOT_MARKER
PAGAMENTO_ESPRESSO = web_actions.PAGAMENTO_ESPRESSO
LOOT_PROMPT = web_actions.LOOT_PROMPT
action_actor_override = web_actions.action_actor_override
parse_party_action_lines = web_actions.parse_party_action_lines
is_unverified_spell_cast = web_actions.is_unverified_spell_cast
resolve_web_spell_cast = web_actions.resolve_web_spell_cast
web_export_kind = web_actions.web_export_kind
create_web_export = web_actions.create_web_export
applica_riposo_lungo_web = web_actions.applica_riposo_lungo_web
applica_riposo_narrato = web_actions.applica_riposo_narrato
execute_slash = web_actions.execute_slash
aggiorna_ambiente_web = web_actions.aggiorna_ambiente_web
applica_bottino_dm = web_actions.applica_bottino_dm
applica_risposta_dm = web_actions.applica_risposta_dm
perform_action = web_actions.perform_action

def state_revision(data):
    payload = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def presence_snapshot():
    online_adventures = AUTH_STORE.online_adventure_ids()
    online_counts = AUTH_STORE.online_member_counts()
    revision = state_revision([sorted(online_adventures), online_counts])
    return online_adventures, online_counts, revision


def build_api_state(user):
    online_adventures, online_counts, presence_revision = presence_snapshot()
    rosters = AUTH_STORE.adventure_rosters(online_adventures, user["id"])
    joined_ids = {aid for aid, roster in rosters.items() if roster["joined"]}
    owned_name_keys = {name.casefold() for name in AUTH_STORE.character_names(user["id"])}
    with LOCK:
        adventures = safe_adventures(storie_visibili=rosters, note_visibili=joined_ids)
        visible_adventures = [a for a in adventures.values() if a["id"] in rosters]
        visible_character_keys = owned_name_keys | {
            name.casefold() for adventure in visible_adventures
            if adventure["id"] in joined_ids and adventure_engine(adventure) == ironsworn_fork.MOTORE_DND
            for name in adventure["party"]
        }
        characters = DB.carica_tutti_personaggi(nomi=visible_character_keys)
        iron_sheets = IRONSWORN_DB.schede_per_stato(user["id"], [
            name for adventure in visible_adventures
            if adventure_engine(adventure) == ironsworn_fork.MOTORE_IRONSWORN
            for name in adventure["party"]
        ])
    visible_characters = [
        {**character, "owned_by_current_user": name.casefold() in owned_name_keys}
        for name, character in characters.items()
    ]
    own_iron_sheets = [pg for pg, owner in iron_sheets.values() if owner == user["id"]]
    iron_owners = {pg["nome"]: owner for pg, owner in iron_sheets.values()}
    key = api_key_active()
    adventure_data = []
    characters_by_name = {name.casefold(): pg for name, pg in characters.items()}
    for adventure in visible_adventures:
        is_ironsworn = adventure_engine(adventure) == ironsworn_fork.MOTORE_IRONSWORN
        party_ironsworn = [
            iron_sheets[lookup][0] for name in adventure["party"]
            if (lookup := name.strip().casefold()) in iron_sheets
        ] if is_ironsworn else []
        view = adventure_view(
            adventure, user, party_ironsworn=party_ironsworn, proprietari_ironsworn=iron_owners,
        )
        view.update(rosters[adventure["id"]])
        if is_ironsworn and view["joined"]:
            session = adventure.get("stato_dungeon", {}).get(ironsworn_avventura.CHIAVE_STATO, {})
            view["danger_pending"] = bool(session.get("costo_pericolo_in_sospeso")) or any(
                "comando" in roll for roll in session.get("tiro_in_sospeso", {}).values()
            )
            view["danger_resumptions"] = [
                {"actor": pg["nome"], "command": "/" + (ironsworn_sessione.comando_tiro_in_attesa(roll)
                 if roll else ironsworn_sessione.comando_scelta_mossa(choice))}
                for pg in party_ironsworn
                if not pg.get("morto") and iron_owners[pg["nome"]] == user["id"]
                and ((roll := ironsworn_sessione.tiro_in_attesa(session, pg["nome"])) or
                     (choice := ironsworn_sessione.scelta_mossa_in_attesa(session, pg["nome"])))
            ]
            if pending := session.get("narrazione_in_sospeso"):
                view["danger_pending"] = True
                view["narration_pending"] = True
                actor = pending["attore"]
                if iron_owners.get(actor) == user["id"]:
                    view["danger_resumptions"].append({"actor": actor, "command": "/riprendi"})
        view["online_member_count"] = online_counts.get(adventure["id"], 0)
        revision_data = [adventure["revisione_cronaca"], {k: v for k, v in view.items() if k != "storia"}]
        if view["joined"]:
            party_state = party_ironsworn if is_ironsworn else [
                characters_by_name.get(name.casefold()) for name in view["party"]
            ]
            revision_data.extend((adventure["stato_dungeon"], adventure["note"], party_state))
        view["revision"] = state_revision(revision_data)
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
        "presence_revision": presence_revision,
        "adventures": adventure_data,
        "characters": [
            {**character_view(character), "owned_by_current_user": character["owned_by_current_user"]}
            for character in visible_characters
        ],
        "owned_characters": [
            {**character_view(character), **web_characters.character_sheet_details(character, game),
             "inventario": game.formatta_inventario(character.copy())}
            for name, character in characters.items() if name.casefold() in owned_name_keys
        ],
        "my_characters": [character_view(character) for name, character in characters.items()
                          if name.casefold() in owned_name_keys and not character.get("deceduto") and character["pf_attuali"] > 0],
        "cemetery": cemetery,
        "ironsworn_cemetery": [
            ironsworn_character_view(pg)
            for pg in own_iron_sheets
            if pg.get("morto")
        ],
        "ironsworn": {
            "characters": [
                {**ironsworn_character_view(pg), "inventario": pg.get("inventario", [])}
                for pg in own_iron_sheets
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
        "key_set": bool(key), "ai_provider": key.provider,
        "db": "PostgreSQL remoto" if DATABASE_IS_REMOTE else game.DB_FILE,
    }

PAGE_FILE = os.path.join(ROOT, "templates", "index.html")
with open(PAGE_FILE, "r", encoding="utf-8") as page_file:
    PAGE = page_file.read()

from web_py.web_handler import WebHandler


def main():
    global PORT, WEB_USERNAME, WEB_PASSWORD
    if len(sys.argv) > 1 and not sys.argv[1].startswith("--"):
        game.API_KEY_ATTIVA = sys.argv[1].strip()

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
