import html
import io
import json
import os
import re
import sys
import threading
import uuid
import webbrowser
from contextlib import redirect_stdout
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import dnd_fork as game


ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)
HOST = "127.0.0.1"
PORT = 8765
DB = game.DnDDatabase(game.DB_FILE)
LOCK = threading.Lock()


def api_key_active():
    key = getattr(game, "API_KEY_ATTIVA", "")
    if not key:
        key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        key = game.carica_api_key_salvata()
    return key


def json_response(handler, status, data):
    payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(payload)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(payload)


def body_json(handler):
    size = int(handler.headers.get("Content-Length", "0"))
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
        "livello": character["livello"],
        "allineamento": character["allineamento"],
        "pf_attuali": character["pf_attuali"],
        "pf_max": character["pf_max"],
        "ca": character["ca"],
        "mo": character["mo"],
        "pe": character["pe"],
    }


def adventure_view(adventure):
    party = adventure.get("party") or [adventure.get("eroe", "Valen di Corvobianco")]
    storia = adventure.get("storia", [])
    return {
        "id": adventure["id"],
        "titolo": adventure["titolo"],
        "party": party,
        "data": adventure.get("data", ""),
        "modulo_pdf": adventure.get("modulo_pdf", ""),
        "modalita": adventure.get("stato_dungeon", {}).get("modalita_gioco", game.MODALITA_GIOCO),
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


def capture_console(callback):
    output = io.StringIO()
    with redirect_stdout(output):
        result = callback()
    text = output.getvalue().strip()
    return text, result


def execute_slash(adventure, party, action):
    stripped = action.strip()
    lower = stripped.lower()
    eroi = party

    if lower in ("/help", "/aiuto", "/help pdf", "/comandi pdf"):
        if lower in ("/help pdf", "/comandi pdf"):
            text, _ = capture_console(lambda: game.aggiorna_manuale_comandi_pdf(forza=True, silenzioso=False))
        else:
            text = game.HELP_TESTO
        return True, text

    if lower.startswith("/inventario"):
        name = stripped[len("/inventario"):].strip()
        if name and name.lower() not in ("party", "tutti"):
            selected = next((e for e in eroi if e["nome"].lower() == name.lower()), None)
            text, _ = capture_console(lambda: game.mostra_inventario(selected) if selected else print("Personaggio non trovato."))
        else:
            text, _ = capture_console(lambda: game.mostra_inventario_party(eroi))
        return True, text

    if lower in ("", "/magia"):
        text, _ = capture_console(lambda: game.mostra_grimorio_e_incantesimi(eroi[0]))
        return True, text

    if lower.startswith("/lancia"):
        text, _ = capture_console(lambda: game.gestisci_comando_lancia(DB, eroi, adventure, stripped))
        return True, text

    if lower.startswith("/memorizza"):
        text, _ = capture_console(lambda: game.memorizza_incantesimo_eroe(DB, eroi[0]))
        return True, text

    if lower.startswith("/torcia"):
        subcmd = stripped[len("/torcia"):].strip()
        text, _ = capture_console(lambda: game.gestisci_comando_torcia(DB, eroi, adventure, subcmd))
        return True, text

    if lower.startswith("/ambiente"):
        subcmd = stripped[len("/ambiente"):].strip()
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

    if lower.startswith("/riposo"):
        text, _ = capture_console(lambda: game.gestisci_comando_riposo(DB, eroi, adventure))
        return True, text

    if lower in ("/scheda pdf", "/schedapdf", "/esporta scheda"):
        text, _ = capture_console(lambda: print(game.esporta_scheda_pdf_a4(eroi[0])))
        return True, text

    if lower.startswith("/mappa pdf") or lower.startswith("/mappapdf") or lower == "/esporta mappa":
        text, _ = capture_console(lambda: print(game.esporta_mappa_pdf_a4(adventure, eroi)))
        return True, text

    if lower.startswith("/esporta"):
        text, _ = capture_console(lambda: print(game.esporta_cronaca_avventura(DB, adventure, eroi)))
        return True, text

    if lower in ("/suoni", "/suoni test"):
        sub = lower[len("/suoni"):].strip()
        if sub == "test":
            text, _ = capture_console(game.testa_effetti_sonori)
        else:
            game.SUONI_ATTIVI = not game.SUONI_ATTIVI
            text = "Effetti sonori attivi." if game.SUONI_ATTIVI else "Effetti sonori disattivati."
        return True, text

    return False, ""


class WebHandler(BaseHTTPRequestHandler):
    server_version = "DndScatolaRossa/1.0"

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/" or path == "/index.html":
            self.send_response(200)
            payload = PAGE.encode("utf-8")
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if path == "/api/state":
            with LOCK:
                adventures = safe_adventures()
                characters = safe_characters()
            key = api_key_active()
            json_response(self, 200, {
                "adventures": [adventure_view(v) for v in adventures.values()],
                "characters": [character_view(v) for v in characters.values()],
                "classes": [
                    {"key": k, "nome": v["classe"], "livello_max": v["max_liv"]}
                    for k, v in game.CLASSI_BASE.items()
                ],
                "modules": game.elenca_moduli_pdf(),
                "key_set": bool(key),
                "db": game.DB_FILE,
            })
            return
        json_response(self, 404, {"error": "Endpoint non trovato"})

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            data = body_json(self)

            if path == "/api/character":
                name = str(data.get("nome", "")).strip()
                class_key = str(data.get("classe", "1"))
                alignment = str(data.get("allineamento", "Legale"))
                level = int(data.get("livello", 1))
                base = game.CLASSI_BASE.get(class_key, game.CLASSI_BASE["1"])
                if not name:
                    name = f"{base['classe']} {len(safe_characters()) + 1}"
                level = max(1, min(level, base["max_liv"]))
                pf_max = max(1, base["dado_vita"] + game.mod_caratteristica(base["costituzione"]))
                hero = {
                    "nome": name,
                    "classe": base["classe"],
                    "livello": level,
                    "allineamento": alignment,
                    "immortale": False,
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
                    DB.salva_personaggio(hero)
                json_response(self, 200, {"ok": True, "character": character_view(hero)})
                return

            if path == "/api/adventure":
                title = str(data.get("titolo", "")).strip()
                party_names = data.get("party") or []
                party_names = [str(name).strip() for name in party_names if str(name).strip()]
                if not party_names:
                    json_response(self, 400, {"error": "Seleziona almeno un personaggio."})
                    return
                characters = safe_characters()
                party_names = [name for name in party_names if name in characters]
                if not party_names:
                    json_response(self, 400, {"error": "Personaggi non validi."})
                    return

                module_name = str(data.get("modulo", "")).strip()
                module_pdf = ""
                module_text = ""
                if module_name:
                    module_path = os.path.join(game.MODULI_DIR, os.path.basename(module_name))
                    if os.path.isfile(module_path):
                        module_pdf = os.path.basename(module_path)
                        module_text, b64 = game.prepara_contenuto_modulo(module_path)
                        if not module_text and b64:
                            module_pdf = os.path.abspath(module_path)

                if title:
                    adventure_title = title
                elif module_name:
                    adventure_title = os.path.splitext(os.path.basename(module_name))[0].replace("_", " ").replace("-", " ")
                else:
                    adventure_title = game.SCENARI_AVVENTURA["1"][0]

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
                        "modalita_gioco": data.get("modalita", "interattiva"),
                        "torcia_turni": 6,
                        "torcia_attiva": True,
                        "frequenza_incontri": "raro",
                    },
                }
                prompt = f"Gruppo di avventurieri: {', '.join(party_names)}. {scenario_prompt}"
                mode = adventure["stato_dungeon"]["modalita_gioco"]
                if mode == "classica":
                    prompt += "\n" + "\n".join(game.genera_batteria_dadi(name)["testo"] for name in party_names)
                adventure["storia"] = [{"role": "user", "parts": [{"text": prompt}]}]
                with LOCK:
                    DB.salva_metadati_avventura(adventure)
                    DB.aggiungi_messaggio(adventure_id, "user", prompt)

                key = api_key_active()
                if not key:
                    json_response(self, 400, {"error": "Chiave Gemini non configurata."})
                    return
                party = get_party(adventure, characters)
                pdf_path = module_pdf if module_pdf and not module_text and os.path.isfile(module_pdf) else None
                response = game.chiama_gemini(
                    adventure["storia"], key,
                    game.costruisci_system_prompt(party, adventure),
                    pdf_path=pdf_path,
                    desc_attesa="sta generando la scena iniziale",
                )
                adventure["storia"].append({"role": "model", "parts": [{"text": response}]})
                with LOCK:
                    DB.aggiungi_messaggio(adventure_id, "model", response)
                    DB.salva_metadati_avventura(adventure)
                json_response(self, 200, {"ok": True, "adventure": adventure_view(adventure)})
                return

            if path == "/api/action":
                adventure_id = str(data.get("adventure_id", ""))
                action = str(data.get("action", "")).strip()
                if not action:
                    json_response(self, 400, {"error": "Inserisci un'azione."})
                    return
                adventures = safe_adventures()
                adventure = adventures.get(adventure_id)
                if not adventure:
                    json_response(self, 404, {"error": "Avventura non trovata."})
                    return
                characters = safe_characters()
                party = get_party(adventure, characters)

                slash, slash_output = execute_slash(adventure, party, action)
                if slash:
                    clean_output = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", slash_output)
                    json_response(self, 200, {"ok": True, "output": clean_output, "adventure": adventure_view(adventure)})
                    return

                key = api_key_active()
                if not key:
                    json_response(self, 400, {"error": "Chiave Gemini non configurata."})
                    return

                st_d = adventure.setdefault("stato_dungeon", {})
                for warning in game.aggiorna_tempo_e_torce(adventure, party):
                    action += "\n" + warning
                turn = (len(adventure["storia"]) // 2) + 1
                encounter = game.verifica_incontro_errante(adventure, turn)
                if encounter:
                    action += "\n" + encounter
                if st_d.get("modalita_gioco") == "classica":
                    action += "\n" + "\n".join(game.genera_batteria_dadi(e["nome"])["testo"] for e in party)
                if adventure.get("buio_totale"):
                    action += "\n[STATO AMBIENTALE: BUIO TOTALE.]"

                adventure["storia"].append({"role": "user", "parts": [{"text": action}]})
                with LOCK:
                    DB.aggiungi_messaggio(adventure_id, "user", action)

                pdf_path = adventure.get("modulo_pdf") if adventure.get("modulo_pdf") and not adventure.get("modulo_testo") else None
                response = game.chiama_gemini(
                    adventure["storia"], key,
                    game.costruisci_system_prompt(party, adventure),
                    pdf_path=pdf_path,
                    desc_attesa="sta valutando la scena",
                )
                adventure["storia"].append({"role": "model", "parts": [{"text": response}]})
                game.aggiorna_party_da_riquadro(party, response)
                for hero in party:
                    DB.salva_personaggio(hero)
                with LOCK:
                    DB.aggiungi_messaggio(adventure_id, "model", response)
                    DB.salva_metadati_avventura(adventure)
                json_response(self, 200, {"ok": True, "adventure": adventure_view(adventure)})
                return

            if path == "/api/delete":
                adventure_id = str(data.get("adventure_id", ""))
                with LOCK:
                    DB.elimina_avventura(adventure_id)
                json_response(self, 200, {"ok": True})
                return

            json_response(self, 404, {"error": "Endpoint non trovato"})
        except Exception as exc:
            json_response(self, 500, {"error": str(exc)})

    def log_message(self, format, *args):
        return


PAGE = r"""<!doctype html>
<html lang="it">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>D&D - Scatola Rossa</title>
  <style>
    :root { --red:#9c1c20; --gold:#d5ad55; --ink:#191512; --paper:#efe6cf; --panel:#fffaf0; --green:#4a6944; }
    * { box-sizing:border-box; }
    body { margin:0; background:#17130f; color:var(--ink); font-family:Georgia, "Times New Roman", serif; }
    header { height:58px; display:flex; align-items:center; justify-content:space-between; padding:0 20px;
      background:linear-gradient(90deg,#321313,var(--red)); color:white; border-bottom:3px solid var(--gold); }
    header h1 { margin:0; font-size:21px; letter-spacing:.5px; }
    header .status { font-size:13px; color:#f4dda0; }
    main { height:calc(100vh - 58px); display:grid; grid-template-columns:280px 1fr 300px; }
    aside, section { min-height:0; }
    aside { background:var(--paper); border-right:1px solid #baaa88; overflow:auto; padding:14px; }
    aside.right { border-right:0; border-left:1px solid #baaa88; }
    .panel { background:var(--panel); border:1px solid #b7a778; border-radius:4px; padding:12px; margin-bottom:12px; }
    .panel h2 { margin:0 0 10px; color:var(--red); font-size:16px; border-bottom:1px solid #d5cba8; padding-bottom:6px; }
    button, select, input, textarea { font:inherit; }
    button { border:1px solid #7c2626; background:#a83336; color:white; border-radius:3px; padding:7px 10px; cursor:pointer; }
    button.secondary { background:#eee3c5; color:#351818; border-color:#99865f; }
    button.danger { background:#65201f; }
    button:disabled { opacity:.55; cursor:not-allowed; }
    input, select, textarea { width:100%; border:1px solid #aa9a70; background:#fffdf7; padding:8px; border-radius:3px; }
    label { display:block; font-size:12px; margin:7px 0 3px; color:#5d5138; }
    .adv { width:100%; text-align:left; margin:4px 0; background:#fffdf7; color:var(--ink); border-color:#bbaa82; }
    .adv.active { background:#eadba9; border-color:#9c1c20; }
    .adv-wrap { display:flex; gap:4px; margin:4px 0; }
    .adv-wrap .adv { margin:0; flex:1; }
    .adv-delete { width:34px; padding:5px; background:#65201f; }
    .chat { background:#faf6e9; display:flex; flex-direction:column; }
    #messages { flex:1; overflow:auto; padding:20px 28px; }
    .message { max-width:900px; margin:0 auto 14px; white-space:pre-wrap; line-height:1.48; }
    .message.user { border-left:3px solid #7c8b67; padding:9px 12px; background:#f0ead8; }
    .message.model { border-left:3px solid var(--red); padding:9px 12px; background:white; }
    .composer { border-top:1px solid #b8a985; background:#e9dfc2; padding:12px 16px; }
    .composer-row { display:flex; gap:8px; }
    .composer textarea { resize:none; height:48px; }
    .composer button { width:90px; }
    #output { min-height:30px; padding:8px 12px 0; color:#74302e; font-size:13px; }
    .hero { border-bottom:1px dashed #baa978; padding:7px 0; }
    .hero strong { color:var(--red); }
    .muted { color:#756d5a; font-size:12px; }
    .grid { display:grid; grid-template-columns:1fr 1fr; gap:8px; }
    .keyrow { display:flex; gap:6px; }
    .keyrow input { flex:1; }
    .hidden { display:none !important; }
    @media (max-width:900px) {
      main { grid-template-columns:220px 1fr; }
      aside.right { display:none; }
    }
  </style>
</head>
<body>
<header>
  <h1>D&amp;D - Scatola Rossa</h1>
  <div class="status" id="status">Caricamento...</div>
</header>
<main>
  <aside>
    <div class="panel">
      <h2>Avventure</h2>
      <div id="adventureList"></div>
      <button class="secondary" style="width:100%;margin-top:8px" id="newBtn">Nuova avventura</button>
    </div>
    <div class="panel">
      <h2>Personaggi</h2>
      <div id="characterList"></div>
      <button class="secondary" style="width:100%;margin-top:8px" id="newCharBtn">Nuovo personaggio</button>
    </div>
  </aside>
  <section class="chat">
    <div id="messages"></div>
    <div id="output"></div>
    <div class="composer">
      <div class="composer-row">
        <textarea id="action" placeholder="Descrivi l'azione oppure usa un comando, ad esempio /inventario"></textarea>
        <button id="sendBtn">Invia</button>
      </div>
    </div>
  </section>
  <aside class="right">
    <div class="panel">
      <h2>Partita</h2>
      <div id="party"></div>
    </div>
  </aside>
</main>

<dialog id="characterDialog">
  <form method="dialog" style="min-width:min(420px,90vw)">
    <h2 style="color:#9c1c20">Nuovo personaggio</h2>
    <label>Nome</label><input id="charName" required>
    <label>Classe</label><select id="charClass"></select>
    <label>Allineamento</label><select id="charAlignment"><option>Legale</option><option>Neutrale</option><option>Caotico</option></select>
    <label>Livello</label><input id="charLevel" type="number" min="1" value="1">
    <div style="display:flex;gap:8px;margin-top:14px">
      <button value="cancel" class="secondary">Annulla</button>
      <button value="ok" id="createChar">Crea</button>
    </div>
  </form>
</dialog>

<dialog id="adventureDialog">
  <form method="dialog" style="min-width:min(520px,90vw)">
    <h2 style="color:#9c1c20">Nuova avventura</h2>
    <label>Titolo</label><input id="advTitle" placeholder="Opzionale">
    <label>Personaggi</label><select id="advParty" multiple size="5"></select>
    <label>Modulo PDF</label><select id="advModule"><option value="">Scenario predefinito</option></select>
    <label>Modalita</label><select id="advMode"><option value="interattiva">Interattiva - dadi reali</option><option value="classica">Classica - autodadi</option></select>
    <div style="display:flex;gap:8px;margin-top:14px">
      <button value="cancel" class="secondary">Annulla</button>
      <button value="ok" id="createAdv">Inizia</button>
    </div>
  </form>
</dialog>

<script>
let state = null;
let activeId = null;

async function api(url, data) {
  const res = await fetch(url, data ? {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)} : {});
  const json = await res.json();
  if (!res.ok) throw new Error(json.error || 'Errore');
  return json;
}

function escapeHtml(value) {
  const div = document.createElement('div');
  div.textContent = value;
  return div.innerHTML;
}

async function refresh() {
  state = await api('/api/state');
  document.getElementById('status').textContent =
    `${state.characters.length} personaggi | ${state.adventures.length} avventure | ${state.key_set ? 'Gemini configurato' : 'Chiave mancante'} | DB: ${state.db}`;

  const list = document.getElementById('adventureList');
  list.innerHTML = '';
  state.adventures.forEach(a => {
    const wrap = document.createElement('div');
    wrap.className = 'adv-wrap';
    const b = document.createElement('button');
    b.className = 'adv' + (a.id === activeId ? ' active' : '');
    b.textContent = a.titolo;
    b.onclick = () => { activeId = a.id; renderActive(); renderAdventureList(); };
    const del = document.createElement('button');
    del.className = 'adv-delete';
    del.textContent = '×';
    del.title = 'Elimina avventura';
    del.onclick = async () => {
      if (!confirm(`Eliminare "${a.titolo}"?`)) return;
      await api('/api/delete',{adventure_id:a.id});
      if (activeId === a.id) activeId = null;
      await refresh();
    };
    wrap.appendChild(b);
    wrap.appendChild(del);
    list.appendChild(wrap);
  });
  renderAdventureList();

  const chars = document.getElementById('characterList');
  chars.innerHTML = state.characters.map(c =>
    `<div class="hero"><strong>${escapeHtml(c.nome)}</strong><br><span class="muted">${escapeHtml(c.classe)} Liv. ${c.livello} | PF ${c.pf_attuali}/${c.pf_max}</span></div>`
  ).join('');

  document.getElementById('charClass').innerHTML = state.classes.map(c =>
    `<option value="${c.key}">${escapeHtml(c.nome)} (max Liv. ${c.livello_max})</option>`
  ).join('');
  document.getElementById('advModule').innerHTML = '<option value="">Scenario predefinito</option>' +
    state.modules.map(m => `<option value="${escapeHtml(m)}">${escapeHtml(m)}</option>`).join('');
  document.getElementById('advParty').innerHTML = state.characters.map(c =>
    `<option value="${escapeHtml(c.nome)}">${escapeHtml(c.nome)} - ${escapeHtml(c.classe)} Liv. ${c.livello}</option>`
  ).join('');
  if (!activeId && state.adventures.length) activeId = state.adventures[0].id;
  renderActive();
}

function renderAdventureList() {
  document.querySelectorAll('.adv').forEach((b,i) => {
    b.classList.toggle('active', state.adventures[i]?.id === activeId);
  });
}

function renderActive() {
  const adv = state?.adventures.find(a => a.id === activeId);
  const messages = document.getElementById('messages');
  const party = document.getElementById('party');
  if (!adv) {
    messages.innerHTML = '<div class="message">Seleziona o crea un\'avventura.</div>';
    party.innerHTML = '';
    return;
  }
  messages.innerHTML = adv.storia.map(m =>
    `<div class="message ${m.role === 'model' ? 'model' : 'user'}">${escapeHtml(m.text)}</div>`
  ).join('');
  messages.scrollTop = messages.scrollHeight;
  party.innerHTML = adv.party.map(name => {
    const c = state.characters.find(x => x.nome === name);
    return c ? `<div class="hero"><strong>${escapeHtml(c.nome)}</strong><br>${escapeHtml(c.classe)} Liv. ${c.livello}<br>PF ${c.pf_attuali}/${c.pf_max} | CA ${c.ca}</div>` : '';
  }).join('');
}

document.getElementById('newCharBtn').onclick = () => document.getElementById('characterDialog').showModal();
document.getElementById('createChar').onclick = async (event) => {
  event.preventDefault();
  const dialog = document.getElementById('characterDialog');
  try {
    await api('/api/character',{
      nome:document.getElementById('charName').value,
      classe:document.getElementById('charClass').value,
      allineamento:document.getElementById('charAlignment').value,
      livello:parseInt(document.getElementById('charLevel').value || '1')
    });
    dialog.close();
    document.getElementById('charName').value = '';
    await refresh();
  } catch(e) { alert(e.message); }
};

document.getElementById('newBtn').onclick = () => {
  if (!state.characters.length) { alert('Crea prima almeno un personaggio.'); return; }
  document.getElementById('adventureDialog').showModal();
};
document.getElementById('createAdv').onclick = async (event) => {
  event.preventDefault();
  const select = document.getElementById('advParty');
  const party = [...select.selectedOptions].map(o => o.value);
  if (!party.length) { alert('Seleziona almeno un personaggio.'); return; }
  const send = document.getElementById('sendBtn');
  send.disabled = true;
  try {
    const result = await api('/api/adventure',{
      titolo:document.getElementById('advTitle').value,
      party,
      modulo:document.getElementById('advModule').value,
      modalita:document.getElementById('advMode').value
    });
    activeId = result.adventure.id;
    document.getElementById('adventureDialog').close();
    await refresh();
  } catch(e) { alert(e.message); }
  finally { send.disabled = false; }
};

document.getElementById('sendBtn').onclick = sendAction;
document.getElementById('action').onkeydown = e => {
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendAction(); }
};
async function sendAction() {
  if (!activeId) { alert('Seleziona un\'avventura.'); return; }
  const actionInput = document.getElementById('action');
  const action = actionInput.value.trim();
  if (!action) return;
  const send = document.getElementById('sendBtn');
  send.disabled = true;
  document.getElementById('output').textContent = 'Il Dungeon Master sta valutando...';
  try {
    const result = await api('/api/action',{adventure_id:activeId,action});
    actionInput.value = '';
    document.getElementById('output').textContent = result.output || '';
    await refresh();
  } catch(e) {
    document.getElementById('output').textContent = e.message;
  } finally {
    send.disabled = false;
  }
}

refresh().catch(e => document.getElementById('status').textContent = e.message);
</script>
</body>
</html>
"""


def main():
    global PORT
    if len(sys.argv) > 1 and not sys.argv[1].startswith("--"):
        game.API_KEY_ATTIVA = sys.argv[1].strip()
    else:
        game.API_KEY_ATTIVA = api_key_active()

    server = ThreadingHTTPServer((HOST, PORT), WebHandler)
    url = f"http://{HOST}:{PORT}"
    print(f"D&D Scatola Rossa web: {url}")
    print("Premi Ctrl+C per fermare il server.")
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
