"""Handler HTTP del frontend D&D; la logica è mantenuta nel modulo core."""
import logging
from ASIA import correzione
from ASIA.moduli import carica_modulo
from ASIA.orchestratore import Turno
from urllib.parse import parse_qs

from db_backend import DatabaseUnavailable
import web_py.web_main as core
from web_py import web_characters, web_sponsorship, web_suggestions
from character_creation import CARATTERISTICHE
from web_py.web_character_creation import METODO_FLESSIBILE, applica_tiri_becmi_web, genera_tiri_becmi_web

AMBIENTE_PROMPT = core.AMBIENTE_PROMPT
AUTH_STORE = core.AUTH_STORE
BaseHTTPRequestHandler = core.BaseHTTPRequestHandler
DB = core.DB
ExitStack = core.ExitStack
IRONSWORN_DB = core.IRONSWORN_DB
IS_RENDER = core.IS_RENDER
LOCK = core.LOCK
LOOT_PROMPT = core.LOOT_PROMPT
RAZZA_PER_CLASSE_BECMI = core.RAZZA_PER_CLASSE_BECMI
RAZZE_PERSONAGGIO = core.RAZZE_PERSONAGGIO
ROOT = core.ROOT
PAGE = core.PAGE
SimpleCookie = core.SimpleCookie
adventure_engine = core.adventure_engine
adventure_lock_for = core.adventure_lock_for
adventure_view = core.adventure_view
aggiorna_ambiente_web = core.aggiorna_ambiente_web
api_key_active = core.api_key_active
api_key_status = core.api_key_status
applica_risposta_dm = core.applica_risposta_dm
body_json = core.body_json
build_api_state = core.build_api_state
character_view = core.character_view
create_ironsworn_adventure = core.create_ironsworn_adventure
create_web_export = core.create_web_export
datetime = core.datetime
editable_character_view = core.editable_character_view
game = core.game
get_party = core.get_party
ironsworn_character_view = core.ironsworn_character_view
ironsworn_fork = core.ironsworn_fork
ironsworn_personaggio = core.ironsworn_personaggio
json = core.json
json_response = core.json_response
os = core.os
perform_action = core.perform_action
regole_aggiuntive = core.regole_aggiuntive
regole_sessione = core.regole_sessione
ricompense_web = core.ricompense_web
safe_adventures = core.safe_adventures
safe_characters = core.safe_characters
url_quote = core.url_quote
urlsplit = core.urlsplit
uuid = core.uuid
validate_character_edit = core.validate_character_edit
web_auth = core.web_auth
web_export_kind = core.web_export_kind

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
        try:
            self.handle_get()
        except DatabaseUnavailable:
            self.database_unavailable()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return
        except Exception:
            logging.getLogger(__name__).exception("Richiesta GET non riuscita")
            json_response(self, 500, {"error": "Errore durante il caricamento dei dati."})

    def database_unavailable(self):
        logging.getLogger(__name__).warning("Connessione al database non disponibile")
        json_response(self, 503, {"error": "Database temporaneamente non disponibile. Riprova tra poco."})

    def handle_get(self):
        url = urlsplit(self.path)
        path = url.path
        if path == "/health":
            json_response(self, 200, {"status": "ok"})
            return
        static_files = {
            "/app.webmanifest": ("app.webmanifest", "application/manifest+json"),
            "/service-worker.js": ("service-worker.js", "application/javascript; charset=utf-8"),
            "/javascript/app.js": (os.path.join("javascript", "app.js"), "application/javascript; charset=utf-8"),
            "/css/app.css": (os.path.join("css", "app.css"), "text/css; charset=utf-8"),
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
                if path in ("/service-worker.js", "/app.webmanifest", "/javascript/app.js", "/css/app.css")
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
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(payload)
            return
        if path == "/api/sponsorship":
            with LOCK:
                settings = core.SPONSORSHIP.get()
            json_response(self, 200, settings if settings["enabled"] else {"enabled": False})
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
                    sponsorship = core.SPONSORSHIP.get()
                json_response(self, 200, {
                    "users": AUTH_STORE.list_users(), "api_key": api_key_status(), "adventures": adventures,
                    "sponsorship": sponsorship,
                })
            except (OSError, ValueError) as exc:
                json_response(self, 500, {"error": str(exc)})
            return
        user = self.require_auth()
        if user is None:
            return
        if path == "/api/state":
            state = build_api_state(user)
            revision = core.state_revision(state)
            known_revision = parse_qs(url.query).get("revision", [None])[0]
            if known_revision == revision:
                json_response(self, 200, {"unchanged": True})
            else:
                json_response(self, 200, {**state, "revision": revision})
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
            with LOCK:
                settings = core.AI.save(data)
            json_response(self, 200, {"ok": True, "api_key": settings})
            return
        json_response(self, 404, {"error": "Endpoint amministrazione non trovato."})

    def do_POST(self):
        path = urlsplit(self.path).path
        try:
            if path == "/api/admin/sponsorship":
                if self.require_admin():
                    data = body_json(self, web_sponsorship.MAX_BODY_BYTES)
                    with LOCK:
                        settings = core.SPONSORSHIP.save(data)
                    json_response(self, 200, {"ok": True, "sponsorship": settings})
                return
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
                _, _, revision = core.presence_snapshot()
                json_response(self, 200, {"ok": True, "presence_revision": revision})
                return

            if path.startswith("/api/admin/"):
                self.handle_admin_post(path, data)
                return

            user = self.require_auth()
            if user is None:
                return

            if path == "/api/tutorial/skip":
                AUTH_STORE.hide_first_game_tutorial(user["id"])
                json_response(self, 200, {"ok": True})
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
                if operation not in ("load", "save", "correggi") or not adventure_id or not name:
                    json_response(self, 400, {"error": "Richiesta di modifica non valida."})
                    return
                if not AUTH_STORE.is_adventure_owner(user["id"], adventure_id):
                    json_response(self, 403, {"error": "Solo il creatore può modificare i personaggi dell'avventura."})
                    return
                with LOCK:
                    adventures = safe_adventures()
                    engine = adventure_engine(adventures.get(adventure_id, {}))
                    affected_ids = {aid for aid, item in adventures.items() if adventure_engine(item) == engine and any(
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
                        is_ironsworn = engine == ironsworn_fork.MOTORE_IRONSWORN
                        names = adventure.get("party") or [adventure.get("eroe", "")]
                        canonical = next((item for item in names if item.casefold() == name.casefold()), None)
                        if canonical is None:
                            json_response(self, 404, {"error": "Personaggio non presente nel party."})
                            return
                        hero = IRONSWORN_DB.carica(canonical) if is_ironsworn else safe_characters().get(canonical)
                        if hero is None:
                            json_response(self, 404, {"error": "Personaggio non presente nel party."})
                            return
                        current_ids = {aid for aid, item in adventures.items() if adventure_engine(item) == engine and any(
                            member.casefold() == canonical.casefold() for member in (item.get("party") or [item.get("eroe", "")])
                        )}
                        if not current_ids.issubset(affected_ids):
                            json_response(self, 409, {"error": "Il personaggio è stato assegnato a un'altra avventura. Riprova."})
                            return
                        view = web_characters.editable_ironsworn_view if is_ironsworn else editable_character_view
                        current = view(hero)
                        if operation == "correggi":
                            if not is_ironsworn or hero.get("morto"):
                                raise ValueError("Seleziona un personaggio Ironsworn vivo.")
                            if data.get("baseline") != correzione.versione(adventure, hero):
                                json_response(self, 409, {"error": "La partita è cambiata. Riapri /correggi."})
                                return
                            changes = core.orchestratore.correggi(adventure, hero, data.get("changes"))
                            updated = web_characters.validate_ironsworn_edit(hero, changes) if changes else hero
                            labels = correzione.SCENA | correzione.INDICATORI
                            fields = ", ".join(labels[k] for k in data["changes"] if k in labels)
                            message = f"[Correzione del creatore: {canonical} — campi aggiornati: {fields}.]"
                            with DB.conn:
                                if changes:
                                    IRONSWORN_DB.salva(updated, commit=False)
                                DB.salva_metadati_avventura(adventure, commit=False)
                                DB.aggiungi_messaggio(adventure_id, "model", message, commit=False)
                            current = view(updated)
                        if operation == "save":
                            if adventure["stato_dungeon"].get("ironsworn", {}).get("narrazione_in_sospeso"):
                                raise ValueError("Prima completa la narrazione con /riprendi.")
                            if data.get("baseline") != current:
                                json_response(self, 409, {"error": "La scheda è cambiata nel frattempo. Chiudi e riaprila prima di salvare."})
                                return
                            changes = data.get("changes")
                            if not isinstance(changes, dict):
                                raise ValueError("Seleziona almeno un campo modificabile valido.")
                            if is_ironsworn:
                                updated = web_characters.validate_ironsworn_edit(hero, changes)
                                if "supply" in changes and not updated.get("morto"):
                                    gruppo = [updated] + [
                                        pg for pg in web_characters.ironsworn_party(adventure, IRONSWORN_DB)
                                        if pg["nome"] != canonical and not pg.get("morto")
                                    ]
                                    ironsworn_personaggio.condividi_provviste(gruppo)
                                    with DB.conn:
                                        for pg in gruppo:
                                            IRONSWORN_DB.salva(pg, commit=False)
                                else:
                                    IRONSWORN_DB.salva(updated)
                            else:
                                updated = validate_character_edit(hero, changes, adventure)
                                DB.salva_personaggio(updated, permette_zero_pf="morte_5e" in regole_sessione.regole_attive(adventure))
                            if not is_ironsworn and any(field in changes for field in ("pf_attuali", "deceduto")):
                                for aid in current_ids:
                                    related = adventures[aid]
                                    rules = related.setdefault("stato_dungeon", {}).setdefault("stato_regole_deterministiche", {})
                                    rules.setdefault("tiri_salvezza_morte", {}).pop(hero["nome"], None)
                                    DB.salva_metadati_avventura(related)
                            fields = ", ".join(str(field) for field in changes)
                            DB.aggiungi_messaggio(adventure_id, "model", f"[Correzione del creatore: {hero['nome']} — campi aggiornati: {fields}.]")
                            current = view(updated)
                json_response(self, 200, {"ok": True, "character": canonical, "values": current, "engine": engine})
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

            if path == "/api/ironsworn/character/advance":
                name = str(data.get("character", "")).strip()
                operation = data.get("operation")
                if operation not in ("load", "buy", "upgrade") or not name:
                    raise ValueError("Richiesta di avanzamento non valida.")
                asset = data.get("asset")
                ability = data.get("ability")
                if operation != "load" and (not isinstance(asset, str) or not asset):
                    raise ValueError("Seleziona una carta.")
                if operation == "upgrade" and type(ability) is not int:
                    raise ValueError("Seleziona un’abilità.")
                with LOCK:
                    if IRONSWORN_DB.proprietario(name) != user["id"]:
                        json_response(self, 403, {"error": "Puoi spendere XP solo per i tuoi personaggi."})
                        return
                    affected_ids = core.ironsworn_character_adventure_ids(name) if operation != "load" else set()
                with ExitStack() as locks:
                    for aid in sorted(affected_ids):
                        locks.enter_context(adventure_lock_for(aid))
                    with LOCK:
                        pg = IRONSWORN_DB.carica(name)
                        if not pg or IRONSWORN_DB.proprietario(name) != user["id"] or pg.get("morto"):
                            json_response(self, 403, {"error": "Puoi far avanzare solo un tuo personaggio vivo."})
                            return
                        if operation != "load":
                            if not core.ironsworn_character_adventure_ids(name).issubset(affected_ids):
                                json_response(self, 409, {"error": "Il personaggio ha cambiato avventura. Riprova."})
                                return
                            try:
                                if operation == "buy":
                                    ironsworn_personaggio.acquista_asset(pg, asset)
                                else:
                                    ironsworn_personaggio.abilita_abilita(pg, asset, ability)
                            except KeyError as exc:
                                raise ValueError("Carta sconosciuta.") from exc
                            IRONSWORN_DB.salva(pg)
                json_response(self, 200, {"ok": True, "advancement": web_characters.ironsworn_advancement_view(pg)})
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

            if path == "/api/character/roll":
                json_response(self, 200, genera_tiri_becmi_web(self.session_token()))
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
                hero = {
                    "nome": name,
                    "classe": base["classe"],
                    "razza": race,
                    "livello": level,
                    "allineamento": alignment,
                    "immortale": False,
                    "deceduto": False,
                    **{caratteristica: base[caratteristica] for caratteristica in CARATTERISTICHE},
                    "equip": list(base["equip"]),
                    "mo": base["mo"],
                    "pe": base["xp"][level - 1],
                }
                metodo = data.get("metodo", "standard")
                if metodo == METODO_FLESSIBILE:
                    hero = applica_tiri_becmi_web(hero, data, self.session_token())
                elif metodo != "standard":
                    raise ValueError("Seleziona un metodo valido per le caratteristiche.")
                pf_max = max(1, base["dado_vita"] + game.mod_caratteristica(hero["costituzione"]))
                hero.update(
                    pf_attuali=pf_max,
                    pf_max=pf_max,
                    ca=base["ca_base"] - game.mod_caratteristica(hero["destrezza"]),
                )
                game.sincronizza_statistiche_becmi(hero)
                with LOCK:
                    if any(existing.casefold() == name.casefold() for existing in safe_characters()):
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
                configuration = [
                    user["id"], engine, str(data.get("titolo", "")).strip().casefold(),
                    [str(name).strip() for name in (data.get("party") or []) if str(name).strip()],
                    os.path.basename(str(data.get("modulo", "")).strip()),
                ]
                if engine == ironsworn_fork.MOTORE_DND:
                    rules = regole_aggiuntive.CatalogoRegoleAggiuntive.normalizza_selezione(
                        data.get("regole_aggiuntive", [])
                    )
                    configuration.extend([data.get("modalita", "interattiva"), sorted(rules)])
                adventure_id = "adv_" + uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(configuration)).hex
                with adventure_lock_for(adventure_id):
                    with LOCK:
                        existing = safe_adventures().get(adventure_id)
                    if existing and AUTH_STORE.is_adventure_owner(user["id"], adventure_id):
                        json_response(self, 200, {"ok": True, "adventure": adventure_view(existing, user)})
                        return
                    self.create_adventure(user, data, adventure_id)
                return

            if path == "/api/action":
                adventure_id = str(data.get("adventure_id", ""))
                action = str(data.get("action", "")).strip()
                actor = data.get("actor", "")
                group = data.get("group", False)
                if not isinstance(actor, str) or not isinstance(group, bool):
                    raise ValueError("Seleziona un personaggio valido.")
                if not action:
                    json_response(self, 400, {"error": "Inserisci un'azione."})
                    return
                if len(action) > 4000:
                    json_response(self, 400, {"error": "L'azione non può superare 4000 caratteri."})
                    return
                suggestion_id = data.get("suggestion_id")
                if suggestion_id is not None and not isinstance(suggestion_id, str):
                    raise ValueError("Suggerimento non valido.")
                reject_suggestion = data.get("reject_suggestion", False)
                if type(reject_suggestion) is not bool:
                    raise ValueError("Decisione sulla proposta non valida.")
                manual_roll = data.get("manual_roll")
                if manual_roll is not None and (
                    not isinstance(manual_roll, dict) or not isinstance(manual_roll.get("id"), str)
                    or not isinstance(manual_roll.get("values"), list) or not 1 <= len(manual_roll["values"]) <= 8
                    or any(type(value) is not int or not 1 <= value <= 100 for value in manual_roll["values"])
                ):
                    raise ValueError("Valori dei dadi non validi.")
                status, result = perform_action(
                    adventure_id, action, user, actor.strip(), group, suggestion_id, manual_roll,
                    reject_suggestion=reject_suggestion,
                )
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
        except DatabaseUnavailable:
            self.database_unavailable()
        except (ValueError, TypeError) as exc:
            json_response(self, 400, {"error": str(exc)})
        except Exception as exc:
            json_response(self, 500, {"error": str(exc)})

    def create_adventure(self, user, data, adventure_id):
        engine = str(data.get("motore") or ironsworn_fork.MOTORE_DND)
        if not ironsworn_fork.motore_valido(engine):
            json_response(self, 400, {"error": "Motore di gioco sconosciuto."})
            return
        if not ironsworn_fork.motore_disponibile(engine):
            json_response(self, 400, {"error": "Il motore selezionato non è ancora giocabile."})
            return
        if engine == ironsworn_fork.MOTORE_IRONSWORN:
            status, result = create_ironsworn_adventure(user, data, adventure_id)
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
            json_response(self, 400, {"error": "Chiave del provider IA non configurata."})
            return

        module_name = str(data.get("modulo", "")).strip()
        module_pdf, module_text = carica_modulo(game.MODULI_DIR, module_name, game.prepara_contenuto_modulo, key)

        if title:
            adventure_title = title
        elif module_name:
            adventure_title = os.path.splitext(os.path.basename(module_name))[0].replace("_", " ").replace("-", " ")
        else:
            adventure_title = game.SCENARI_AVVENTURA["1"][0]

        with LOCK:
            if core.has_duplicate_adventure(adventure_title, party_names, engine):
                json_response(self, 409, core.DUPLICATE_ADVENTURE_ERROR)
                return

        catalogo = []
        if module_pdf:
            catalogo_input = module_text or "Analizza il modulo PDF allegato."
            catalogo_risposta = game.chiama_gemini(
                [{"role": "user", "parts": [{"text": catalogo_input}]}], key,
                ricompense_web.CATALOGO_PROMPT,
                pdf_path=module_pdf if not module_text else None,
                desc_attesa="sta indicizzando le ricompense del modulo",
            )
            try:
                catalogo = ricompense_web.interpreta_catalogo(catalogo_risposta)
            except ValueError as exc:
                logging.getLogger(__name__).info("Catalogo ricompense avventura %s: %s", adventure_id, exc)

        scenario_prompt = ("Apri la scena iniziale prevista dal modulo selezionato."
                           if module_pdf else game.SCENARI_AVVENTURA["1"][1])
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
        response = core.orchestratore.esegui(
            game.chiama_gemini, adventure, party, key, Turno.INIZIO,
            LOOT_PROMPT + AMBIENTE_PROMPT + ricompense_web.istruzioni([]) + web_suggestions.BECMI_PROMPT,
        )
        aggiorna_ambiente_web(adventure, response)
        death_saves_enabled = "morte_5e" in regole_sessione.regole_attive(adventure)
        response = applica_risposta_dm(response, party, adventure, death_saves_enabled, allow_rest=False)
        if ricompense_web.MARKER.search(response):
            response = ricompense_web.MARKER.sub("", response).strip()
        with LOCK:
            if core.has_duplicate_adventure(adventure_title, party_names, engine):
                json_response(self, 409, core.DUPLICATE_ADVENTURE_ERROR)
                return
            for hero in party:
                DB.salva_personaggio(hero, permette_zero_pf=death_saves_enabled)
            DB.salva_metadati_avventura(adventure)
            with DB.conn:
                _, scartati = ricompense_web.registra_catalogo(DB.conn, adventure_id, catalogo)
                response = ricompense_web.applica(DB.conn, adventure, party, response,
                                                 bonus_mo='pe_oro' in selected_rules)
            if scartati:
                logging.getLogger(__name__).info("Catalogo ricompense avventura %s: %d voci scartate", adventure_id, scartati)
            adventure["storia"].append({"role": "model", "parts": [{"text": response}]})
            DB.aggiungi_messaggio(adventure_id, "user", prompt)
            DB.aggiungi_messaggio(adventure_id, "model", response)
            AUTH_STORE.add_member(user["id"], adventure_id)
            AUTH_STORE.set_member_character(user["id"], adventure_id, party_names[0])
            AUTH_STORE.add_adventure_owner(user["id"], adventure_id)
        json_response(self, 200, {"ok": True, "adventure": adventure_view(adventure, user)})
        return

    def log_message(self, format, *args):
        _ = format, args

