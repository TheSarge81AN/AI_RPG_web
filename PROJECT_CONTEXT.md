# Contesto progetto: D&D Scatola Rossa

## Scopo

Applicazione Python da terminale che usa Google Gemini come Dungeon Master per campagne basate sulle regole storiche D&D BECMI. Il repository contiene un gioco CLI completo, persistenza locale SQLite, mappe e schede in PDF generati nativamente, effetti sonori, moduli PDF di avventura e partita LAN TCP.

La priorita operativa per modifiche future e mantenere la coerenza con il codice reale, distinguendo chiaramente il punto d'ingresso principale dalle copie storiche.

## Stato reale del repository

- Entry point principale documentato: `dnd-fork.py`.
- Alias locale identico: `dnd_fork.py` (stesso contenuto di `dnd-fork.py`).
- Versione monolitica precedente equivalente: `dnd.py` e `dnd-v9_1_5.py` (stesso contenuto).
- `dnd-fork.py` e la variante piu recente: aggiunge gestione chiave Gemini da file locale, variabile d'ambiente, argomento CLI e menu `[K]`.
- `dnd-v9_1_5.py`, `dnd.py`, `dnd-v9_1_4.py`, `dnd-v9_1_3.py`, `dnd-v9_1.py`, `dnd-v9_0.py` e `dnd_legacy_pre915.py` sono snapshot storici, non moduli da importare.
- `db_manager.py` e un modulo SQLite autonomo/demo separato dal motore persistente interno a `dnd-fork.py`. Non viene importato dagli entry point verificati.
- Nessun file di dipendenze, framework o suite di test automatica: la base usa esclusivamente la standard library Python.
- Tutti i file Python principali compilano con `python -m compileall`.
- Non sono presenti database SQLite nel repository allo stato iniziale: sono dati generati/runtime e ignorati da Git.

## Avvio

```bash
python dnd-fork.py
python dnd-fork.py LA_CHIAVE_GEMINI
python dnd-fork.py --join IP_HOST
```

## Interfaccia web

Il file `dnd_web.py` espone un'interfaccia locale su `http://127.0.0.1:8765`.

```bash
python dnd_web.py
python dnd_web.py LA_CHIAVE_GEMINI
```

La pagina usa API HTTP JSON sulla stessa sorgente `dnd_becmi.db` e riusa funzioni di `dnd-fork.py` per personaggi, avventure, Gemini, comandi e PDF. Funzionalita web:

- menu avventure con selezione ed eliminazione;
- creazione personaggio;
- creazione avventura e selezione modulo PDF;
- cronaca in tempo reale e invio azioni;
- comandi `/...` attraverso la casella azione;
- riepilogo party.

Il server e vincolato a loopback per uso locale. Non espone LAN automaticamente; fermarlo con `Ctrl+C`.

La chiave viene risolta in questo ordine per avvio normale:

1. argomento CLI;
2. variabile `GEMINI_API_KEY`;
3. file `.gemini_api_key`;
4. richiesta interattiva.

Il file `.gemini_api_key` viene scritto con permessi Unix `0600` dove supportato. Le credenziali non devono essere versionate.

## Architettura

Il programma e prevalentemente monolitico: configurazione, modelli dati, SQLite, chiamate REST, UI ANSI, audio, PDF, LAN e loop di gioco stanno nel singolo entry point. La separazione logica e ottenuta tramite classi e funzioni.

### Flusso principale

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
- Riposo breve/lungo e recupero PF.
- Reazione 2d6 e morale mostri.
- Mostri erranti con frequenza configurabile e cooldown.
- Modalita interattiva con chiamata dadi reali; modalita classica con autodadi.
- Party locale e host/client LAN sulla porta `5555`.
- Audio 8-bit con sintesi `.wav` se mancanti.
- Gemini con elenco di modelli fallback e fallback HTTP REST tramite `curl`.
- PDF: schede personaggio, mappe tattiche/dossier e manuale comandi.
- Esportazione cronache Markdown.
- Controllo automatico hash/manuale PDF all'avvio.

## Struttura repository

```text
dnd-fork.py                 Entry point principale
dnd_fork.py                 Alias esatto del punto d'ingresso
dnd.py / dnd-v9_1_5.py      Copia storica della versione precedente
db_manager.py               Database demo indipendente non usato dal gioco
avventure_dnd.json          Seed/migrazione avventure legacy
personaggi_dnd.json         Seed/migrazione personaggi legacy
salvataggio_dnd.json        Snapshot legacy
manuale_comandi_dnd.pdf     Manuale generato
moduli_pdf/                 Moduli PDF importabili
cronache/                   Cronache Markdown generate
mappe/                      Mappe A4 PDF generate
schede/                     Schede A4 PDF generate
suoni/                      Effetti WAV
PROJECT_CONTEXT.md          Questo documento
README.md                   Installazione e guida utente
.gitignore                  Credenziali, DB e output ignorati
```

## File principali da modificare

Per nuove funzionalita di gioco modificare prima `dnd-fork.py`. Aggiornare `dnd-fork.py` e `dnd_fork.py` solo se si vuole mantenere l'alias identico: al momento sono copie byte-identiche.

Non propagare modifiche agli snapshot `dnd-v9_*.py` salvo una migrazione/versioning esplicitamente richiesta.

`db_manager.py` descrive uno schema diverso da quello del gioco principale. Non presumere che metodi o tabelle siano condivisi.

## Integrazione Gemini

- Richieste inviate tramite `subprocess`/`curl`, non tramite SDK Python.
- Il prompt di sistema e costruito da `costruisci_system_prompt()`.
- La storia usa il formato Gemini `role/user|model` con blocchi `parts[].text`.
- Sono presenti normalizzazioni di fallback dei contenuti restituiti e fallback tra modelli.
- La finestra/cronologia puo essere compressa per evitare prompt troppo grandi.
- Timeout e modelli sono configurati nelle costanti e in `chiama_gemini()`.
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
- Client: avviabile con menu o `python dnd-fork.py --join IP`.
- Il protocollo scambia dizionari Python serializzati come pacchetti JSON.
- Operazioni LAN devono preservare il database dell'host come fonte autorevole.

## Requisiti pratici

- Python 3.10 o superiore suggerito.
- `curl` disponibile sul sistema per Gemini.
- Terminale con supporto ANSI consigliato.
- Nessun ambiente virtuale o pacchetto pip richiesto dal codice principale.
- Su Windows usare Python nel terminale con percorsi in backslash ed evitare dipendenze Unix non guardate.

## Validazione attuale

Verifica minima:

```bash
python -m compileall dnd-fork.py dnd_fork.py dnd.py dnd-v9_1_5.py db_manager.py
```

Non esiste uno script ufficiale di test. Per una modifica mirata, creare o usare uno snippet diretto che eserciti la funzione modificata senza avviare Gemini o una partita interattiva. I test devono coprire: migrazioni SQLite, salvataggi JSON, calcoli BECMI, parsing comandi/dadi, generazione PDF e timeout/fallback API.

## Precauzioni per agenti

- Partire da `dnd-fork.py`, non dagli snapshot storici.
- Usare `apply_patch`/patch chirurgici nel file principale.
- Mantenere compatibile SQLite e i dati JSON gia presenti.
- Non registrare o committare `.gemini_api_key`, `dnd_becmi.db`, export, PDF runtime o WAL.
- Verificare sempre sintassi prima e dopo modifiche.
- Non introdurre dipendenze se la stessa funzione e implementabile con standard library.
- Quando si aggiunge un comando slash, aggiornare: parser/comando in-game, `HELP_TESTO`, hash/manuale PDF e README se la feature e visibile all'utente.
- Quando si modifica la persistenza, aggiungere migrazione compatibile in `_crea_schema()` e verificare righe gia esistenti.
