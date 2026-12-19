# Contesto progetto: D&D Scatola Rossa

## Scopo

Applicazione Python con interfaccia web per BECMI e Ironsworn e versione da terminale per BECMI. La versione web coordina i turni narrativi con [ASIA 1.0](AI_EVOLUZIONE.md). Il repository contiene un gioco CLI completo, persistenza locale SQLite, mappe e schede in PDF generati nativamente, effetti sonori, moduli PDF di avventura e partita LAN TCP.

La priorita operativa per modifiche future e mantenere la coerenza con il codice reale, distinguendo chiaramente il punto d'ingresso principale dalle copie storiche.

## Stato reale del repository

- Entry point CLI: `dnd_fork.py` (con underscore) e l'unico motore BECMI: contiene `main()` con guard `__main__`, menu principale, sessione, LAN e utility; viene importato anche dal server web (`web_py/web_main.py` lo carica come modulo `game`).
- Il file `dnd-fork.py` (con trattino), citato in vecchie versioni di questa documentazione, non esiste nel repository: è stato assorbito da `dnd_fork.py`.
- Entry point web: `dnd_web.py`, launcher di cinque righe che invoca `web_py.web_main.main()`; il core del server sta in `web_py/web_main.py`.
- `backup/` contiene gli snapshot storici `dnd-fork.py`, `dnd.py`, `dnd-v9_1_5.py`, `dnd-v9_1_4.py`, `dnd-v9_1_3.py`, `dnd-v9_1.py`, `dnd-v9_0.py` e `dnd_legacy_pre915.py`: non moduli da importare né entry point da usare.
- `db_manager.py` e un modulo SQLite autonomo/demo separato dal motore persistente interno a `dnd_fork.py`. Non viene importato dagli entry point verificati.
- `requirements.txt` dichiara `google-genai`, `httpx`, `psycopg[binary]` e `pypdf`.
- Tutti i file Python principali compilano con `python -m compileall`.
- Non sono presenti database SQLite nel repository allo stato iniziale: sono dati generati/runtime e ignorati da Git.

## Ramo Ironsworn

Il motore di regole e ambientazione basato su Ironsworn, sviluppato originariamente sul ramo `Ironsworn`, e integrato in `IRONSWORN/`: e costruito a moduli. Il modulo principale è `ironsworn_fork.py` (tiro azione, tiro progresso, slancio); i moduli successivi vengono aggiunti accanto e orchestrati da esso. Ironsworn è disponibile solo nell'interfaccia web (`dnd_web.py`, scelta del motore nel dialogo "Nuova avventura"), non nella CLI. Le avventure PDF per Ironsworn stanno in `moduli_ironsworn_pdf/` (D&D in `moduli_pdf/`): il dialogo web mostra i moduli della cartella del motore scelto. I dati di regole Ironsworn provengono dal submodule git `vendor/datasworn` (https://github.com/rsek/datasworn, `git submodule update --init`), caricati con `ironsworn_fork.carica_datasworn()`. La barra del titolo web mostra modello e fonte/copyright del motore (`INFO_MOTORI`). Moduli del motore: `ironsworn_dadi` (tiri), `ironsworn_dati` (Datasworn), `ironsworn_personaggio` (in Ironsworn non esistono classi/razze: statistiche 3/2/2/1/1, 3 asset e origine), `ironsworn_tracce`, `ironsworn_mosse`, `ironsworn_oracoli`, `ironsworn_sessione` (comandi `/mossa`, `/oracolo`, `/voto`... e prompt DM), orchestrati da `ironsworn_fork.py`. A questi si aggiungono `ironsworn_avventura` (esecuzione dei comandi, prompt DM e stato avventura), `ironsworn_bestiario` (nemici Datasworn per rango) e `ironsworn_asset_it` (descrizioni asset in italiano). I personaggi Ironsworn sono nella tabella indipendente `personaggi_ironsworn` (`ironsworn_db.py`, proprietario nella colonna `proprietario_id`), separata da `personaggi`/`web_character_owners` di D&D; API web `/api/ironsworn/character` (+`/delete`) e pannello "Personaggi Ironsworn"; il dialogo "Nuovo personaggio" ha un radio button per scegliere il modello (D&D o Ironsworn). Le avventure Ironsworn sono giocabili dal web (`ironsworn_avventura.py`, `create_ironsworn_adventure` e `perform_ironsworn_action` in `dnd_web.py`): `stato_dungeon["motore"] == "ironsworn"` esclude `get_party`, la proprietà D&D e l'export; i personaggi si caricano da `personaggi_ironsworn` (proprietario via `IRONSWORN_DB.proprietario`), tracce e registro stanno in `stato_dungeon["ironsworn"]`; i comandi `/mossa /oracolo /si /voto /completa` sono risolti dal motore e poi narrati da Gemini (`[ESITO DEL MOTORE]`), gli altri comandi sono solo consultazione, `/dm` fa domande fuori gioco e `Nome: azione` agisce con un altro proprio personaggio. Senza PDF l'avventura può partire da oracolo (`modulo="__oracolo__"`: `genera_spunto` tira regione, guaio, ruolo/obiettivo PNG, azione e tema e li passa al DM come Quest Starter). Fonti di avventure in `moduli_ironsworn_pdf/LEGGIMI.txt`. Test: `python -m unittest test_ironsworn_fork test_ironsworn_motore test_ironsworn_web`.

## Avvio

```bash
python dnd_fork.py
python dnd_fork.py LA_CHIAVE_GEMINI
python dnd_fork.py --join IP_HOST
```

## Interfaccia web

`POST /api/adventure` usa un ID derivato da utente, motore, titolo inserito, ordine del party e modulo. Per BECMI include anche modalità e regole normalizzate. Le richieste con lo stesso ID vengono serializzate nel processo e riutilizzano l’avventura se appartiene al richiedente. La protezione si applica alle nuove avventure di entrambi i motori.

Il file `dnd_web.py` espone l'interfaccia su `http://127.0.0.1:8765` in locale e si adatta a `PORT`/`0.0.0.0` su Render.

```bash
python dnd_web.py
python dnd_web.py LA_CHIAVE_GEMINI
```

La pagina usa API HTTP JSON e riusa funzioni di `dnd_fork.py` per personaggi, avventure, Gemini, comandi e PDF. `DB_LOCATION=local` usa SQLite; una connection string `postgres://`/`postgresql://` usa PostgreSQL tramite `db_backend.py` e `psycopg`, compatibile con Neon. `web_py/web_auth.py` gestisce account, hash password, cookie di sessione, proprietà personaggi e appartenenza alle avventure. Funzionalita web:

- login con cookie HttpOnly, logout e provisioning account riservato all'amministratore;
- gestione account JSON locale oppure tabella PostgreSQL `web_users` remota, con hash/salt scrypt, reimpostazione password e revoca degli account;
- pagina amministrativa per provider IA, modello e chiavi API, gestione account e pulizia di tutte le avventure (comprese quelle iniziali o senza proprietario);
- pagina `Regole applicate`, accessibile dal pulsante `?` accanto ad Amministrazione per tutti gli utenti autenticati, con riepilogo delle meccaniche, limiti dell'IA e fonti aperte;
- catalogo modulare `BECMI/regole_aggiuntive.py` con opzioni selezionabili per avventura, whitelist API e istruzioni al DM per sorpresa/iniziativa e abilità percentuali del Ladro; le selezioni sono conservate nello stato dungeon JSON;
- personaggi associati all'account che li crea, eliminabili dall'interfaccia; l'eliminazione li rimuove dai party delle avventure ma è bloccata se il personaggio è l'ultimo membro di un'avventura;
- i personaggi morti sono persistiti e mostrati nel Cimitero degli Eroi con il titolo dell'avventura in cui sono caduti; non sono ammessi ad azioni di gioco, nuove avventure o join; risultati dei comandi slash esposti nel drawer condiviso con l'inventario;
- elenco e join delle sole avventure con creatore online, verificato anche dal server al join; la presenza usa `web_sessions.last_seen_at` e un heartbeat ogni 10 secondi con timeout di 90 secondi, indipendente dal polling della cronaca; le avventure senza proprietario non vengono elencate;
- azioni e risposte del DM salvate nel database configurato e visualizzate dagli altri partecipanti tramite polling ogni 2,5 secondi;
- azioni concorrenti serializzate per singola avventura per preservare l'ordine del transcript;
- eliminazione consentita solo al creatore dell'avventura;
- selezione modulo PDF, inventario, comandi slash, cronaca e riepilogo party.

L'amministratore è identificato da `WEB_USERNAME` e `DnD_USER_PASSWORD`; su Render la password è generata dal Blueprint. Solo l'amministratore può creare, aggiornare ed eliminare account nella pagina admin. Gli account giocatore sono definiti in `utenti_web.json` con salt/hash scrypt in modalità locale, oppure nella tabella `web_users` del DB PostgreSQL remoto; mai password in chiaro. La pagina salva la scelta del provider e i modelli in `web_ai`. Le chiavi sono separate per provider e restano sul server. Vedi la [configurazione IA](README.md#motore-narrativo-web). Gli endpoint di gioco richiedono un account autenticato; `/health` resta pubblico e i cookie su Render sono marcati `Secure`.

`DB_LOCATION=local` (default, anche `LOCAL`) usa SQLite e conserva account in `utenti_web.json`; su Render richiede `DND_DATA_DIR` sul disco persistente `/var/data`. Se `DB_LOCATION` è una URI PostgreSQL (`postgres://` o `postgresql://`), personaggi, inventario, avventure, messaggi, note, account, sessioni e associazioni sono salvati in PostgreSQL (Neon supportato via `psycopg`). Un eventuale `utenti_web.json` viene importato all'avvio remoto solo se `web_users` è vuota; le operazioni account successive agiscono sul DB. Il file `.gemini_api_key` rimane locale: con un filesystem effimero usa la variabile `GEMINI_API_KEY` o un disco persistente. Il Blueprint Render predefinito usa SQLite su disco persistente da 1 GB e piano Starter; Neon consente di spostare i dati DB fuori dal filesystem, ma il piano Render Free resta effimero e può sospendere il servizio. La conversione del DB SQLite esistente a PostgreSQL non è automatica; pianificare una migrazione prima di cambiare backend.

Per il motore CLI la chiave viene risolta nell'ordine: argomento CLI, `GEMINI_API_KEY`, `.gemini_api_key`, richiesta interattiva. Per `dnd_web.py` l'argomento CLI ha precedenza; altrimenti `.gemini_api_key` salvata dal pannello admin precede `GEMINI_API_KEY`. Il file chiave usa permessi Unix `0600` dove supportato; `utenti_web.json` è ignorato da Git.

## Architettura

Il programma CLI e prevalentemente monolitico: configurazione, modelli dati, SQLite, chiamate REST, UI ANSI, audio, PDF, LAN e loop di gioco stanno nel singolo entry point `dnd_fork.py`, che il server web importa come modulo `game`. Il server web è il package `web_py/`, il cui core `web_py/web_main.py` coordina handler, azioni, personaggi, autenticazione e utility, e usa `db_backend.py` per selezionare SQLite locale o PostgreSQL remoto. Alla radice del repository alcuni moduli definiscono contratti condivisi indipendenti dall'interfaccia: `rpg_core.py` (comandi e contratto risposta AI), `character_state.py` (stato/inventario/slot), `session_engine.py` (sessione con DM non proattivo), `character_creation.py` (creazione flessibile 3d6, usata da `web_py/web_character_creation.py`) e `ai_gate.py` (gate delle meccaniche autorizzate dalla scena); sono esercitati dalla suite `tests/`.

### Turni web di ASIA 1.0

Consulta gli schemi della [struttura](AI_EVOLUZIONE.md#mappa-del-repository) e del [processo](AI_EVOLUZIONE.md#flusso-di-un-turno-web).

- `web_py/web_main.py` registra le funzioni che preparano il contesto BECMI e Ironsworn. Le vecchie avventure senza motore esplicito usano BECMI.
- `web_py/web_handler.py` avvia le avventure. `web_py/web_actions.py` gestisce i comandi comuni e i turni BECMI. `web_py/web_main.py` gestisce i turni Ironsworn.
- `ASIA/orchestratore.py` riceve a ogni chiamata il provider configurato, il gruppo e la singola avventura. Il [flusso dei turni](AI_EVOLUZIONE.md#come-si-svolge-un-turno) descrive i punti di integrazione con i regolamenti.
- `ASIA/regista.py` salva in `stato_dungeon_json.asia_regia` il piano validato, la revisione e un’impronta dei dati che determinano il rinnovo. I campi facoltativi `svolta` e `riprova_da` controllano la prossima richiesta. Nessuna migrazione è necessaria.
- L’orchestratore esclude `asia_regia` dal contesto dei regolamenti. `ASIA/narratore.py` riceve soltanto `piano.scena` come indicazioni di regia e usa il controllo delle contraddizioni di `memoria_narrativa.py`.
- `avventure.stato_dungeon_json` contiene `memoria_narrativa`, `riassunto_narrativo` e `riassunto_narrativo_automatico` quando presenti. Le colonne `modulo_pdf` e `modulo_testo` restano separate.

### Flusso principale da terminale

1. `main()` richiede/risolve la chiave API.
2. `DnDDatabase` apre `dnd_becmi.db`, abilita foreign key e WAL, crea o migra lo schema.
3. `migra_json_in_sqlite()` migra i dati legacy dal JSON alla prima esecuzione.
4. `menu_principale()` permette creazione/caricamento avventure, personaggi, LAN e utility.
5. `esegui_sessione()` gestisce turni, comandi slash, chiamate Gemini, dadi, torce, riposo, magia e salvataggi.
6. Ogni nuova avventura o personaggio viene conservato nel database; i file JSON restano sorgenti legacy/seme.

### Persistenza SQLite principale

Database: `dnd_becmi.db`

Tabelle principali definite in `DnDDatabase`:

- `personaggi`: statistiche BECMI, PF, CA, PE, allineamenti, incantesimi JSON e campi di stato.
- `inventario`: oggetti collegati al personaggio con eliminazione a cascata.
- `avventure`: titolo, eroe, party JSON, modulo PDF/testo e stato dungeon JSON.
- `messaggi_storia`: transcript ordinato della conversazione per avventura.
- `diario_note`: note di campagna.

Indici:

- `idx_msg_avventura`
- `idx_inv_pg`
- `idx_note_avv`

Migrazioni compatibili all'avvio:

- `party_json`
- `stato_dungeon_json`
- `incantesimi_json`
- `deceduto` nei personaggi; PF a zero o inferiori sono migrati come personaggi deceduti
- `avventura_morte` nei personaggi per registrare il titolo dell'avventura in cui sono caduti

Le colonne JSON sono stringhe serializzate SQLite, da trattare come payload Python dopo `json.loads()`.

### Dati legacy

- `avventure_dnd.json`: avventure pregenerate o salvate nello storico formato JSON.
- `personaggi_dnd.json`: personaggi pregenerati/storici.
- `salvataggio_dnd.json`: vecchio snapshot della storia di gioco.
- `diario_avventura.txt`: diario legacy.

Il database ha priorita una volta migrato. Evitare modifiche alla migrazione senza testare dati gia esistenti.

## Sistemi implementati

- Regole BECMI: 9 classi includendo le estensioni Druido e Paladino, livelli fino al 36°, fasce Basic/Expert/Companion/Master/Immortal, THAC0, attacchi, tiri salvezza e XP.
- Classe, slot, grimorio e memorizzazione incantesimi.
- Tempo di dungeon a turni da 10 minuti, torce, ambienti illuminati e buio totale.
- Il prompt Gemini include i conteggi correnti di torce, razioni e frecce; le scorte salvate sono autorevoli e non vanno ricalcolate dal modello.
- Riposo breve/lungo e recupero PF.
- Reazione 2d6 e morale mostri.
- Mostri erranti con frequenza configurabile e cooldown.
- Modalita interattiva con chiamata dadi reali; modalita classica con autodadi.
- Party locale e host/client LAN sulla porta `5555`.
- Audio 8-bit con sintesi `.wav` se mancanti.
- Interfaccia web HTML/CSS inclusa in `dnd_web.py` (server HTTP standard library, non Flask), con palette Scatola Rossa, Foresta, Arcano e Notte salvata in `localStorage`.
- Gemini tramite SDK ufficiale Python, con elenco di modelli fallback.
- PDF: schede personaggio, mappe tattiche/dossier e manuale comandi.
- Esportazione cronache Markdown.
- Controllo automatico hash/manuale PDF all'avvio.

La pagina web `Regole applicate` distingue i calcoli automatici implementati in `dnd_fork.py` e `BECMI/` dalle procedure delegate al prompt Gemini e dalle estensioni personalizzate. Tra le fonti aperte consigliate cita il Basic Fantasy RPG (CC BY-SA 4.0, riferimento old-school) e gli SRD ufficiali D&D 5.1/5.2.1 (CC BY 4.0, edizione diversa da BECMI): verificare licenze e attribuzione prima di integrare contenuti. Le opzioni aggiuntive per avventura sono definite in `BECMI/regole_aggiuntive.py`, così descrizioni, validazione e istruzioni del DM restano raccolte in un modulo dedicato; la risoluzione resta affidata al DM AI.

## Struttura repository

```text
dnd_web.py                  Launcher web: entry point e deploy Render
dnd_fork.py                 Motore BECMI, entry point CLI e modulo condiviso col web
ASIA/                       Orchestratore, cronaca e gestione dei PDF
ai_provider.py              Provider web e configurazione amministrativa
memoria_narrativa.py        Schede PNG, mondo, contesto e controlli di continuità
web_py/                     Package del server web: web_main (core), web_handler,
                            web_actions, web_characters, web_auth, web_utils,
                            web_sicurezza, web_character_creation, web_suggestions
BECMI/                      Motore e dati BECMI: motore_regole, regole_aggiuntive,
                            regole_sessione, ricompense, ricompense_web,
                            becmi_bestiario, dati/bestiario_srd521.json
IRONSWORN/                  Motore e moduli Ironsworn (fork, dadi, mosse, tracce,
                            oracoli, sessione, avventura, dati, bestiario,
                            personaggio, asset_it, db)
templates/ css/ javascript/ imgs/
                            Template, stili, JavaScript e immagini del frontend
rpg_core.py character_state.py session_engine.py
character_creation.py ai_gate.py
                            Contratti condivisi (comandi, stato, sessione,
                            creazione, gate meccaniche), indipendenti dall'UI
db_backend.py               Adattatore SQLite locale / PostgreSQL remoto
db_manager.py               Modulo demo SQLite autonomo, non usato dagli entry point
tools/estrai_bestiario_srd.py  Rigenera BECMI/dati/bestiario_srd521.json dallo SRD
moduli_pdf/ moduli_ironsworn_pdf/
                            Moduli PDF per i due motori
tests/                      Test pytest dell'applicazione web e dei motori
backup/                     Snapshot storici (dnd.py, dnd-v9_*.py, dnd-fork.py):
                            solo consultazione, non importare né eseguire
PROJECT_CONTEXT.md          Questo documento
README.md                   Installazione e guida utente
```

### Separazione dei motori

- **BECMI** usa `dnd_fork.py`, `BECMI/` e il prompt `costruisci_system_prompt()`.
- **Ironsworn** usa i moduli in `IRONSWORN/` e il prompt `ironsworn_avventura.prompt_sistema()`.
- `dnd_fork.py` non deve importare moduli Ironsworn né generare prompt Ironsworn.
- Le avventure Ironsworn conservano tracce e registro in `stato_dungeon["ironsworn"]`.
- Il bestiario BECMI è in `BECMI/dati/bestiario_srd521.json`; non duplicare il file in `dati/`.

### Cache del JavaScript

`javascript/app.js` è servito con `Cache-Control: no-cache`. Dopo ogni modifica al file, incrementa la versione nella pagina:

```html
<script src="/javascript/app.js?v=2"></script>
```

Questo evita che i browser continuino a eseguire JavaScript obsoleto contro API aggiornate.

## File principali da modificare

Per nuove funzionalita di gioco modificare `dnd_fork.py`: e l'unico file del motore BECMI, usato sia dalla CLI (`main()`/`__main__`) sia dal server web tramite `web_py/web_main.py`. Non esistono piu copie o alias del file.

Non propagare modifiche agli snapshot in `backup/` (`dnd.py`, `dnd-v9_*.py`, `dnd_legacy_pre915.py`, `dnd-fork.py`) salvo una migrazione/versioning esplicitamente richiesta.

`db_manager.py` descrive uno schema diverso da quello del gioco principale. Non presumere che metodi o tabelle siano condivisi.

## Integrazione Gemini

- Richieste inviate con `google-genai` tramite `client.models.generate_content()`.
- La chiave viene passata dal chiamante al client SDK; non viene stampata nei log.
- Sono mantenuti cronologia, istruzioni di sistema, configurazione di generazione e PDF inline.
- L'SDK usa le variabili standard `HTTP_PROXY`/`HTTPS_PROXY` se presenti nell'ambiente.
- Il prompt di sistema e costruito da `costruisci_system_prompt()`.
- La storia usa il formato Gemini `role/user|model` con blocchi `parts[].text`.
- Sono presenti normalizzazioni di fallback dei contenuti restituiti e fallback tra modelli.
- La finestra/cronologia puo essere compressa per evitare prompt troppo grandi.
- Timeout, retry API e fallback modelli sono configurati in `chiama_gemini()`.
- Le chiamate non devono mai essere effettuate con una chiave segreta in log, screenshot o output.

## Comandi e convenzioni

- Comandi utente in-game: prefisso `/` (`/help`, `/inventario`, `/torcia`, `/magia`, `/lancia`, `/riposo`, `/scheda`, `/mappa`, `/modalita`, `/incontri`, `/suoni`, `/esporta`).
- Lingua interna dei testi: italiano.
- Output terminale: codici ANSI; usare le costanti `VERDE`, `GIALLO`, `CIANO`, `ROSSO`, `MAGENTA`, `GRASSETTO`, `DIM`, `RESET`.
- I dati personaggio restano dizionari Python serializzati in SQLite/JSON.
- Stati temporali di avventura vanno preferibilmente in `stato_dungeon_json`, incantesimi in `incantesimi_json`.
- PDF generati sono vettoriali e basati su `zlib`, stream PDF e font/posizionamenti nativi del programma.

## Audio

Cartella `suoni/`. Il motore prova prima player disponibili (`paplay`, `pw-play`, `aplay`) e crea WAV sintetici quando i file mancano. Su Windows le chiamate Linux possono non essere disponibili: il fallback deve restare non bloccante e l'esperienza in terminale Windows non deve dipendere dall'audio.

## LAN

- Host: server TCP locale, porta default `5555`.
- Client: avviabile con menu o `python dnd_fork.py --join IP`.
- Il protocollo scambia dizionari Python serializzati come pacchetti JSON.
- Operazioni LAN devono preservare il database dell'host come fonte autorevole.

## Requisiti pratici

- Python 3.10 o superiore suggerito.
- `google-genai>=1.75.0,<2.0.0` installato da `requirements.txt` (compatibile con Python 3.10+).
- Terminale con supporto ANSI consigliato.
- `curl` non è richiesto per le chiamate Gemini.
- Su Windows usare Python nel terminale con percorsi in backslash ed evitare dipendenze Unix non guardate.

## Validazione attuale

Verifica minima di sintassi:

```bash
python -m compileall dnd_fork.py dnd_web.py db_backend.py BECMI IRONSWORN ASIA web_py
```

Suite di test in `tests/`, eseguita con pytest (vedi README per il baseline e i requisiti dei test browser):

```bash
python -m pytest tests/ -v
```

Per una modifica mirata, creare o usare uno snippet diretto che eserciti la funzione modificata senza avviare Gemini o una partita interattiva. I test devono coprire: migrazioni SQLite, salvataggi JSON, calcoli BECMI, parsing comandi/dadi, generazione PDF e timeout/fallback API.

## Precauzioni per agenti

- Partire da `dnd_fork.py` (CLI/motore BECMI) e da `web_py/` (web), non dagli snapshot in `backup/`.
- Usare `apply_patch`/patch chirurgici nel file principale.
- Mantenere compatibile SQLite e i dati JSON gia presenti.
- Non registrare o committare `.gemini_api_key`, `dnd_becmi.db`, export, PDF runtime o WAL.
- Verificare sempre sintassi prima e dopo modifiche.
- Usare l'SDK Google dichiarato in `requirements.txt` per le chiamate Gemini; evitare altre dipendenze non necessarie.
- Quando si aggiunge un comando slash, aggiornare: parser/comando in-game, `HELP_TESTO`, hash/manuale PDF e README se la feature e visibile all'utente.
- Quando si modifica la persistenza, aggiungere migrazione compatibile in `_crea_schema()` e verificare righe gia esistenti.
