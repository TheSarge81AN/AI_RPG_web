# 🐉 Avventure Fantasy - AI Dungeon Master

**Origine del progetto.** AI_RPG_web è l’evoluzione web di [Dnd_ScatolaRossa](https://github.com/nghtcp/Dnd_ScatolaRossa), il progetto originale per terminale avviato da `nghtcp` a cui `TheSarge81AN` ha contribuito. L’app web supporta BECMI e Ironsworn.

Un gioco di ruolo fantasy testuale con regole BECMI e procedure opzionali ispirate allo SRD 5.2.1, animato dall'intelligenza artificiale come Dungeon Master interattivo (Google Gemini predefinito). Il progetto è indipendente e non affiliato ai titolari delle fonti citate.

Le richieste a Gemini usano l’SDK ufficiale Google `google-genai`. Gli altri provider usano `httpx`.

---

## ✨ Caratteristiche Principali

* **🎲 Modalità Interattiva con Chiamata Dadi Reali**: Il DM AI narra le scene e, nelle situazioni di incertezza, emette una chiamata esplicita (`[CHIAMATA DADO: NomePG - Tira 1d20...]`) e si ferma attendendo il tiro fisico dei dadi o il comando del giocatore prima di proseguire.
* **📜 Motore Regole BECMI Fedele**:
  * 7 classi tradizionali BECMI: Guerriero, Chierico, Mago, Ladro, Nano, Elfo, Halfling; il progetto aggiunge Druido e Paladino.
  * Nel personaggio web Elfo, Nano e Halfling sono classi legate alla rispettiva razza; le altre classi sono selezionabili per Umani.
  * Tabella progressione fino al 36° livello (Basic, Expert, Companion, Master, Immortal).
  * Calcolo THAC0, matrice tiri per colpire, 5 Tiri Salvezza BECMI distinti per classe e livello.
  * Tiri reazione mostri 2d6 e tiri morale 2d6.
* **🕯️ Gestione Torce, Illuminazione & Buio Totale**:
  * Tempo a turni di 10 minuti (con orologio Hh MMm).
  * Riconoscimento automatico di ambienti illuminati (locande, città, luce del giorno) per non sprecare torce.
  * Countdown torce nei dungeon e penalità BECMI in caso di buio totale.
* **🧙‍♂️ Sistema Magia & Grimorio**:
  * 36 incantesimi per cerchi 1-3 (Arcani e Divini).
  * Slot giornalieri calcolati dinamicamente, preparazione, memorizzazione e lancio con `/lancia`.
* **🎒 Gestione Inventario & Zaino**:
  * Visualizzazione suddivisa per Armi/Munizioni, Armature/CA, Zaino/Attrezzatura e Borsello monete d'oro con `/inventario`.
* **📄 Esportazioni Vettoriali PDF A4 Native (senza librerie terze)**:
  * **Schede personaggio A4 PDF** con impaginazione originale del progetto (`/scheda pdf`, Menu `[P]`).
  * **Mappe Tattiche A4 PDF** con griglia blueprint da 10 piedi, stanze, porte segrete, pericoli, token party e dossier descrittivo (`/mappa pdf`).
  * **Manuale Comandi PDF A4** a 2 pagine con auto-sincronizzazione crittografica delle modifiche (`manuale_comandi_dnd.pdf`, `/help pdf`).
* **🎵 Motore Audio Chiptune Retro 8-bit**:
  * Effetti sonori procedurali (dado, colpo critico, fallimento, danno, tesoro, level-up, incantesimo).
  * Riproduzione tramite `paplay`, `pw-play`, `aplay` o beep di riserva.
* **🌐 Multiplayer LAN**:
  * Supporto per party cooperativo e architettura TCP Client/Server per giocare in rete locale.
* **💾 Persistenza SQLite**:
  * Database locale `dnd_becmi.db` con salvataggi automatici a ogni turno e gestione multi-avventura.

---

## 🚀 Requisiti e Installazione

### Requisiti
- **Linux / macOS / WSL** (compatibile con qualsiasi terminale ANSI a 256 colori).
- **Python 3.10+**.
- **SDK ufficiale Google Gemini** (`google-genai`, installato da `requirements.txt`).
- Una chiave API del provider scelto, ad esempio [Google AI Studio](https://aistudio.google.com/app/apikey) per Gemini.

### Installazione
Clona il repository e installa le dipendenze:

```bash
git clone https://github.com/TheSarge81AN/AI_RPG_web.git
cd AI_RPG_web
python -m pip install -r requirements.txt
```

Se la rete richiede un proxy, impostare `HTTP_PROXY` e `HTTPS_PROXY` nell'ambiente prima di installare le dipendenze e avviare il gioco; `pip` e l'SDK Gemini useranno queste variabili.

---

## 🎮 Avvio del Gioco

### ASIA 1.0 — Agente di Supervisione Immersività e Avventura

[Mappa del repository](AI_EVOLUZIONE.md#mappa-del-repository) · [Flusso di un turno web](AI_EVOLUZIONE.md#flusso-di-un-turno-web)

L’orchestratore in `ASIA/orchestratore.py` coordina le scene web di BECMI e Ironsworn nello stesso processo. Distingue apertura, azione, esito già calcolato, ripresa e domanda fuori gioco. Prima prepara il riepilogo e il contesto del regolamento, poi passa la richiesta al provider configurato e controlla la continuità. Le domande fuori gioco non aggiornano lo stato narrativo. I motori di gioco continuano a gestire tiri e costi. La persistenza resta affidata al server web.

Il **Regista** prepara un arco narrativo per ogni avventura e lo aggiorna quando cambiano i fatti rilevanti. Il **Narratore** usa le indicazioni di scena e lascia al giocatore le decisioni. Entrambi usano il provider configurato. La pianificazione aggiunge una richiesta all’apertura e a ogni revisione. Se correggi il riepilogo con `/riassunto testo`, ASIA ricostruisce il piano al prossimo turno narrativo.

ASIA rivaluta il piano quando cambiano il gruppo, i PNG presenti, le alleanze o i viaggi aperti. Se rileva un passaggio mancante nella memoria, può chiedere al provider una verifica aggiuntiva. Per controllare la partita usa `/memoria`. L’amministratore del database può consultare il [registro dei turni](AI_EVOLUZIONE.md#diagnostica-e-continuità).

Per creare una partita da un PDF, scegli il modulo nell’elenco del regolamento. ASIA usa il testo estratto da `pdftotext` o `pypdf` e conservato nel salvataggio (fino a 180.000 caratteri). Per i documenti senza testo estraibile serve Gemini. La scansione, fino a 18 MB, deve rimanere disponibile sul server allo stesso percorso. Se manca il modulo selezionato, la creazione si interrompe.

Per seguire gli sviluppi consulta [Evoluzione di ASIA](AI_EVOLUZIONE.md). Per le informazioni inviate al provider e i limiti dei controlli consulta le [FAQ](FAQ.md).

### Motore narrativo web

La pagina **Amministrazione** dispone i quattro pannelli su quattro colonne da 1280 px, due colonne da 701 a 1279 px e una colonna fino a 700 px. Ogni pannello adatta la propria altezza al contenuto.

Apri **Amministrazione → Motore narrativo**, scegli il provider, controlla il nome del modello e premi **Salva e attiva**. La scelta vale per tutte le partite sul server. Il provider selezionato riceve il contesto delle richieste successive, inclusi cronaca, memoria e dati del modulo. Gli allegati PDF scansionati richiedono Gemini. Per OpenAI scegli un modello Chat Completions compatibile con il parametro `temperature`.

| Provider | Variabile sul server |
| --- | --- |
| Google Gemini | `GEMINI_API_KEY` |
| OpenAI | `OPEN_API_KEY` (fallback `OPENAI_API_KEY`) |
| Anthropic Claude | `CLAUDE_API_KEY` (fallback `ANTHROPIC_API_KEY`) |
| Mistral AI | `MISTRAL_API_KEY` |

Le variabili preferite sono quelle indicate nella tabella. I nomi storici `OPENAI_API_KEY` e `ANTHROPIC_API_KEY` restano accettati come fallback se la variabile principale non è impostata.

### Memoria di BECMI e Ironsworn

Usa `/memoria` per consultare i fatti della partita senza consumare un turno. Il DM aggiorna la memoria con la risposta narrativa. Il server salva i campi validi in `stato_dungeon_json.memoria_narrativa`. I dati precedenti rimangono disponibili se il DM omette l’aggiornamento. Le vecchie note sui PNG vengono conservate nelle relazioni quando arriva una scheda strutturata.

Ogni scheda PNG comprende ruolo, stato, luogo, fazione, personalità, modo di parlare, relazioni, ultima interazione e informazioni riservate. Il comando esclude segreti, conoscenze e obiettivi interni delle schede. Lo stato del mondo registra posizione, momento, presenti e situazione. Luoghi e fazioni tengono traccia di controllo, pericoli, alleanze e rivalità.

A ogni turno il DM riceve una selezione di memoria di circa 10.000 caratteri al massimo, oltre alla cronaca e ai riassunti. Contano i presenti, i riferimenti negli ultimi quattro messaggi e i collegamenti con luoghi e fazioni. Il limite di archiviazione è di 80 voci per categoria e 96.000 caratteri totali.

Prima di registrare una risposta, il server verifica i cambiamenti strutturati e alcune espressioni esplicite della narrazione. Per una contraddizione il server richiede una riscrittura, fino a due per le azioni e gli esiti Ironsworn già registrati. Ogni richiesta al provider può avere un costo. Il server scarta le risposte che restano incoerenti. Gli esiti meccanici già registrati restano validi. I controlli non coprono tutte le possibili contraddizioni in linguaggio naturale.

Il riassunto automatico resta separato e si aggiorna ogni 150 messaggi. Se il proprietario salva un nuovo testo con `/riassunto testo`, la memoria e il riepilogo automatico precedenti vengono azzerati per ricostruire il contesto dalla correzione. In Ironsworn `/riprendi` recupera anche un’azione libera rimasta senza risposta dopo il salvataggio.

### Interfaccia web

In **Nuovo personaggio**, **Annulla** chiude il modulo anche a nome vuoto. Quando crei un’avventura, **Inizia** si disabilita fino alla risposta. Ripetendo la stessa configurazione sullo stesso account, il server restituisce l’avventura già creata. Per crearne un’altra puoi scegliere un titolo diverso.

Per usare il nuovo menu web locale:

```bash
python dnd_web.py
```

Il server apre `http://127.0.0.1:8765`; accedi con l'account amministratore oppure con un account creato dall'amministratore. L'amministratore usa `WEB_USERNAME` e `DnD_USER_PASSWORD`; nel pannello Amministrazione può gestire gli account e configurare il provider IA. Con `DB_LOCATION=local` gli account giocatore sono conservati in `utenti_web.json`; con una connection string PostgreSQL sono conservati nel DB remoto. Le password sono protette con hash e salt, mai in chiaro. In locale, se le variabili admin mancano, vengono richieste nel terminale. È possibile passare la chiave Gemini come argomento:

```bash
python dnd_web.py LA_TUA_CHIAVE_API
```

L'interfaccia web sostituisce il menu e gli input della console per le operazioni principali. Il launcher `dnd_web.py` avvia il server HTTP della Standard Library tramite `web_py/web_main.py`; `web_py/web_handler.py` serve la pagina `templates/index.html` e gli asset statici (non usa Flask); l'utente può scegliere tra le palette Rosso, Foresta, Arcano e Notte dalla schermata di login o dall'intestazione. La scelta viene conservata nel browser.

- login e sessione persistente nel browser; gli account sono creati dall'amministratore;
- gestione amministrativa degli account (JSON locale o tabella PostgreSQL remota) e delle chiavi IA;
- selettore BECMI / Ironsworn sopra il pannello Partita: mostra personaggi e avventure del modello scelto e lo usa per le nuove creazioni. Cambiando modalità la cronaca visualizzata viene ripulita fino alla selezione di una partita. Le vecchie avventure senza motore esplicito sono BECMI; il selettore non modifica i salvataggi;
- creazione ed eliminazione dei personaggi associati al proprio account; l'eliminazione li rimuove dai party delle avventure, ma è bloccata se sono l'ultimo personaggio di un'avventura;
- creazione di avventure e join alle sessioni esistenti usando un proprio personaggio: sono visibili solo le avventure il cui creatore è online e il server verifica nuovamente la presenza quando ci si unisce;
- regole opzionali per avventura: calcoli deterministici parziali sono disponibili su richiesta con `/regola` (iniziativa, attacco/danno, prove, tiri salvezza, tiri contro morte, condizioni registrate e riposi; sorpresa e abilità del Ladro Basic Fantasy). Modificatori e CD sono forniti dall'utente; il motore non simula l'intero combattimento e gli effetti delle condizioni restano al DM. `/regola sorpresa` si usa all'inizio di un incontro, non viene tirato a ogni turno. Per i critici specifica `critico` nel comando danno; `/regola stabilizza "Nome PG" <modificatore Medicina>` tenta la stabilizzazione a CD 10. Il risultato deterministico prevale nel turno del comando; nei turni narrativi successivi prevalgono i riquadri del DM;
- selezione ed eliminazione delle avventure create dal proprio account;
- sidebar con riepilogo partita, richiudibile su schermi mobili; una freccia verso l'alto cliccabile accanto al proprio personaggio indica che ha PE sufficienti per avanzare. Sul web l'avanzamento va confermato con la freccia o `/livello`; i PE non lo applicano automaticamente. Il creatore dell'avventura può consultare con il pulsante a sacchetto le ricompense già conquistate e le quote assegnate, e usare la matita nel pannello Partita per correggere PF, stato di morte, caratteristiche, inventario, incantesimi e slot dei personaggi del party. Le modifiche sono globali al personaggio e condivise anche nelle altre avventure; il server verifica il creatore e rifiuta salvataggi su una scheda modificata nel frattempo;
- pulsante zaino per consultare l'inventario dei membri del party e helper dei comandi web; i risultati dei comandi slash sono mostrati nel drawer;
- i comandi web di esportazione scaricano direttamente i PDF e le cronache Markdown; l'esportazione delle schede di un party scarica un archivio ZIP;
- pagina Cimitero degli Eroi con personaggi a 0 PF o contrassegnati come deceduti, indicazione dell'avventura in cui sono caduti, non selezionabili per nuove avventure o per unirsi a sessioni;
- guida accessibile dal pulsante `?` accanto ad Amministrazione, con un sommario delle funzionalità web e il dettaglio delle regole implementate, dei limiti dell'automazione, delle fonti e delle proposte di estensione;
- manutenzione amministrativa di tutte le avventure, anche iniziali, senza proprietario o con creatore offline, con data dell'ultimo messaggio registrata dal database ed eliminazione singola o completa previa conferma;
- scelta dei moduli in `moduli_pdf/`; il contenuto testuale è fornito al DM come riferimento riservato per adjudicare ricerche e segreti, con istruzioni di rivelarlo solo dopo una scoperta valida; non viene passato al generatore di mappe;
- invio delle azioni al DM; con `/dm <messaggio>` o `/info <messaggio>` si possono porre domande o chiedere correzioni fuori gioco, anche su più righe, senza consumare un turno. La richiesta e la risposta sono condivise nella cronaca; il DM può riportare correzioni nei riquadri, mentre per quelle non recepite è disponibile la matita del creatore;
- consultazione della cronaca, automaticamente suddivisa in pagine da circa 60 righe quando è lunga;
- icona dei dadi in fondo alle richieste di tiro del Master, con apertura in popup.

Gli incantesimi appresi sono registrati nella tabella `incantesimi_appresi` separatamente da quelli preparati. Alla migrazione, maghi ed elfi ricevono solo i nomi riconosciuti nel testo `Libro Incantesimi (...)` dell'inventario; chierici, druidi e paladini ricevono le preghiere già preparate riconosciute. I nomi non presenti nel catalogo non vengono importati. Il libro testuale non è sincronizzato automaticamente con il registro dopo la migrazione: il creatore dell'avventura può aggiungere o correggere gli incantesimi appresi con la matita, usando i nomi esatti del catalogo. Gli incantesimi già preparati ma non appresi restano visibili con un avviso e non possono essere lanciati; il creatore può correggere gli elenchi senza perdere dati automaticamente.

I comandi `/...` possono essere inviati dalla casella azione della pagina; i relativi risultati vengono aperti nel drawer, come l'inventario. Nei turni narrativi i PF nei riquadri del DM aggiornano i personaggi anche se precedentemente modificati dal motore; durante la risoluzione di `/regola` prevale invece il risultato deterministico. Quando è attiva la regola dei tiri salvezza contro morte, 0 PF non significa automaticamente decesso; senza questa regola i personaggi a 0 PF vengono storicizzati come deceduti e mostrati nel Cimitero. Il riposo non annulla lo stato di morte. Se il DM decide una resurrezione, i PF positivi validi nel riquadro nominativo del personaggio o il marcatore interno di resurrezione ne registrano il ritorno in vita; la sola narrazione senza un esito strutturato non modifica il database. I personaggi deceduti non possono giocare né essere selezionati per avviare o unirsi a un'avventura. Dalla pagina Amministrazione è possibile eliminare tutte le avventure con un'azione esplicita e irreversibile. In modalità locale il file utenti viene inizializzato con `{"users": []}` e aggiornato dal pannello; in modalità PostgreSQL i dati account sono memorizzati nella tabella `web_users`. In entrambi i casi sono conservati salt e hash scrypt, mai password in chiaro. Crea o reimposta le password dal pannello amministrativo.

Un riquadro del DM con PF attuali maggiori dei PF massimi o con massimo non positivo non aggiorna i PF; il web segnala l'errore nella cronaca. Chiedi una correzione oppure usa la matita del creatore.

Le torce non si consumano nei comandi di gestione come `/livello`, né negli ambienti illuminati. Il web rileva l'ambiente dalla risposta del DM, quindi il riconoscimento automatico dipende dalla narrazione; usa `/ambiente taverna`, `/ambiente giorno` o `/ambiente dungeon` per impostarlo manualmente e `/ambiente auto` per riattivare il rilevamento automatico. I comandi manuali mantengono l'impostazione fino al ritorno in modalità automatica.

Il DM può segnalare al motore un riposo lungo completato nella narrazione: il risultato calcolato appare nella cronaca e viene salvato. Il riconoscimento dipende dalla risposta del modello; se il risultato non appare, usa `/riposo lungo` per applicare una notte al party senza attendere la console. Con le regole BECMI il motore recupera 1d3 PF per notte, ripristina gli slot e consuma una razione disponibile per personaggio; con `riposo_5e` usa le regole opzionali. `/riposo breve` gestisce la pausa BECMI; per il riposo breve 5e usa `/regola riposo breve "Nome PG" <dadi vita>`. Nessun riposo modifica i personaggi deceduti. Non vengono rielaborati automaticamente i messaggi precedenti.

Nel web le ricompense usano un sistema ibrido: le soglie di avanzamento restano BECMI, mentre i PE dei mostri neutralizzati seguono il grado di sfida dello SRD 5.2.1; i PE per un obiettivo sono stabiliti dal DM. Il DM indica l'evento e i partecipanti, il motore calcola le quote e assegna l'eventuale resto al capo spedizione partecipante (o al primo partecipante). I personaggi deceduti sono esclusi. Il bonus di 1 PE per MO di bottino è selezionabile tra le regole aggiuntive alla creazione della partita; le avventure esistenti lo mantengono. Gli acquisti e i trasferimenti non sono bottino e non danno PE.

Il registro `ricompense_avventura` conserva gli eventi previsti e quelli effettivamente applicati, mentre `quote_ricompense` registra le quote assegnate. L'identificativo stabile di ogni evento impedisce di applicarlo due volte; eventi inattesi o casuali vengono registrati quando il DM li segnala. Alla creazione di una partita con modulo PDF il DM tenta di estrarre un catalogo riservato: l'estrazione può essere incompleta e non assegna alcuna ricompensa. Un GS o un importo non presente nel modulo resta ignoto fino a una decisione esplicita del DM. Il DM AI può omettere, interpretare male o attribuire un identificativo diverso a uno stesso evento: controlla i risultati nella cronaca e usa la matita del creatore per le correzioni. Non vengono ricalcolati PE, monete o oggetti delle cronache precedenti: le ricompense storiche non registrate non compaiono nel pulsante ricompense.

L'applicazione delle quote è transazionale e aggiorna direttamente le schede; eliminare una partita cancella il suo registro, non i PE, le monete e gli oggetti già acquisiti dai personaggi. Il registro e l'assegnazione automatica delle ricompense descritti qui sono disponibili sul web; la CLI mantiene il proprio flusso narrativo precedente. Per gli acquisti con importo esplicito il DM deve segnalare l'acquisto strutturato: il motore verifica personaggio, importo e fondi, sottrae le monete e registra l'oggetto senza attribuire PE. Se le indicazioni sono assenti o contraddittorie, segnala la verifica necessaria.

### Aggiornamenti al JavaScript

Il JavaScript è separato in `javascript/app.js`. Dopo ogni modifica, incrementa la versione del riferimento in `templates/index.html` per invalidare la cache del browser:

```html
<script src="/javascript/app.js?v=2" defer></script>
```

Così i browser non continuano a usare una versione obsoleta del JavaScript.

### Pubblicazione su Render

Il repository include `render.yaml` per creare un Web Service Render con disco persistente (piano Starter a pagamento). Puoi usarlo come Blueprint oppure impostare manualmente:

- **Build Command:** `python -m compileall -q dnd_web.py dnd_fork.py db_backend.py web_py BECMI IRONSWORN`
- **Start Command:** `python dnd_web.py`
- **Health Check Path:** `/health`
- **Environment:** `DB_LOCATION`, `WEB_USERNAME`, `DnD_USER_PASSWORD`, `GEMINI_API_KEY`, `OPEN_API_KEY`, `CLAUDE_API_KEY`, `MISTRAL_API_KEY`
- In modalità locale: disco persistente da almeno 1 GB montato su `/var/data` e `DND_DATA_DIR=/var/data`

Il servizio usa `PORT` fornita da Render e ascolta su `0.0.0.0`. `WEB_USERNAME` identifica l'amministratore e Render genera `DnD_USER_PASSWORD`. L'amministratore crea gli account giocatore dalla pagina Amministrazione; le sessioni attive sono condivise tra account e la cronaca viene aggiornata automaticamente nel browser. Il browser invia un segnale di presenza ogni 10 secondi anche nelle altre pagine dell'applicazione; una sessione non risulta più online dopo 90 secondi senza segnale o al logout. Il creatore resta online se ha almeno un'altra sessione attiva; quando è offline le sue avventure non sono visibili né accessibili per nuovi join. Le avventure senza un creatore associato non vengono mostrate; la loro pulizia resta disponibile all'amministratore. La presenza può essere influenzata dalle sospensioni delle schede o della rete.

**Database e persistenza:** `DB_LOCATION` non distingue maiuscole/minuscole per il valore `local`. In questo caso viene usato SQLite `dnd_becmi.db` e su Render occorre il disco persistente montato su `/var/data` (`DND_DATA_DIR=/var/data`); account e chiave Gemini restano nei file `utenti_web.json` e `.gemini_api_key` sul disco. Se `DB_LOCATION` contiene una connection string `postgres://` o `postgresql://`, l'app usa PostgreSQL remoto per personaggi, avventure, messaggi, account, sessioni e associazioni; il file `utenti_web.json`, se presente al primo avvio e la tabella `web_users` è vuota, viene importato una volta. Per Neon copia la connection string PostgreSQL **pooled** dalla dashboard e impostala in Render come variabile segreta `DB_LOCATION` (in genere inizia con `postgresql://` e include `sslmode=require`); non inserirla nel repository. In modalità remota non è necessario un disco per i dati DB; la chiave salvata dal pannello resta invece locale, quindi usa `GEMINI_API_KEY` oppure conserva `.gemini_api_key` su un disco persistente. Le connessioni PostgreSQL sono gestite da `psycopg`. Passare da SQLite a PostgreSQL non trasferisce automaticamente personaggi, avventure o cronache già salvati nel DB SQLite: esportali/migrali prima del cambio. Il Blueprint è configurato per modalità locale con disco persistente e piano Starter; per usare Neon su Render Free, imposta `DB_LOCATION` nella dashboard, seleziona il piano Free e rimuovi dal servizio sia il disco sia la variabile `DND_DATA_DIR` (il filesystem gratuito resta effimero).

Il repository include lo script principale pronto all'uso:

```bash
python dnd_fork.py
```

### Chiave Gemini per la versione da terminale
Al primo avvio, il programma ti chiederà di inserire la tua chiave API Gemini:
1. **Salvataggio locale facoltativo**: Puoi scegliere di salvarla in `.gemini_api_key` (con permessi protetti `0600`) per non doverla reinserire ai successivi avvii.
2. **Linea di comando**: Puoi passare la chiave direttamente come argomento:
   ```bash
   python dnd_fork.py LA_TUA_CHIAVE_API
   ```
3. **Variabile d'ambiente**: Oppure impostare la variabile:
   ```bash
   export GEMINI_API_KEY="LA_TUA_CHIAVE_API"
   python dnd_fork.py
   ```
4. **Gestione in-game**: Dal Menu Principale, premi `[K]` per visualizzare la chiave mascherata, cambiarla o eliminare il file salvato.

---

## ⌨️ Comandi di Gioco Rapidi

Durante la partita puoi digitare comandi naturali per il DM oppure utilizzare i comandi rapidi:

| Comando | Descrizione |
|---|---|
| `/memoria` | Consulta i fatti registrati per la partita web. |
| `/riassunto` | Leggi il riepilogo del proprietario e gli aggiornamenti automatici. |
| `/riassunto --aggiorna` | Il proprietario può anticipare l’aggiornamento senza attendere la soglia dei 150 messaggi. |
| `/riassunto testo` | Il proprietario sostituisce il riepilogo. Un testo diverso azzera la memoria strutturata e il riepilogo automatico precedenti. |
| `/correggi` | Il creatore apre la rettifica di scena e scheda in Ironsworn. |
| `/riprendi` | In Ironsworn riprende l’ultima azione o l’esito in sospeso senza ripetere il tiro. Premi una volta **Riprendi la narrazione** e attendi. Se il recupero automatico fallisce, il pannello mostra l’errore e permette un nuovo tentativo. |
| `/help` / `/aiuto` | Mostra la guida comandi e le azioni disponibili |
| `/help pdf` | Genera o apre la guida comandi in PDF A4 (`manuale_comandi_dnd.pdf`) |
| `/inventario` | Mostra equipaggiamento, armi, armatura e monete d'oro |
| `/torcia [on\|off]` | Accende o ripone la torcia nello zaino |
| `/livello` | Applica al massimo un livello per personaggio per avventura. I PE in eccesso si conservano per le avventure successive. Il comando non consuma un turno. Per una decisione esplicita del DM sotto soglia, il creatore può correggere livello e PF con la matita |
| `/magia [personaggio]` / `/grimorio [personaggio]` | Mostra slot, incantesimi preparati e incantesimi appresi compatibili con classe e cerchi accessibili |
| `/catalogo [personaggio]` | Mostra i nomi del catalogo generale della classe, inclusi quelli non appresi o di cerchi ancora non accessibili |
| `Nome: /memorizza <incantesimo>` | Prepara un incantesimo appreso in uno slot libero; se il cerchio è pieno e c'è un solo incantesimo preparato, lo sostituisce. Se ce ne sono più tipi usa `Nome: /memorizza <nuovo> \| <preparato>`; gli slot usati non vengono ripristinati |
| `Nome: /lancia <incantesimo>` | Lancia solo un incantesimo preparato e consuma uno slot; i lanci narrativi non autorizzati vengono rifiutati |
| `/riposo` | Effettua un riposo breve (10m) o lungo (8h, recupera PF e slot) |
| `/scheda pdf` | Esporta la scheda del personaggio in PDF vettoriale A4 |
| `/mappa pdf` | Esporta la mappa tattica e il dossier del dungeon in PDF A4 |
| `/modalita` | Alterna tra Modalità Interattiva (chiamata dadi) e Classica |
| `/incontri` | Regola la frequenza dei mostri erranti (raro, normale, frequente, off) |
| `/suoni` | Attiva o disattiva gli effetti sonori retro 8-bit |
| `/esporta` | Salva la cronaca completa dell'avventura in Markdown |

Il DM mantiene la discrezionalità narrativa anche sulle eccezioni alle regole, incluso un eventuale ritorno in vita; il programma aggiorna lo stato del personaggio solo in seguito a una decisione esplicita del DM.

---

## 📁 Struttura del Repository

```text
├── dnd_web.py                    # Launcher del server web multiplayer
├── ASIA/
│   ├── regista.py                # Pianifica sviluppi alternativi per avventura
│   ├── narratore.py              # Interpreta la scena e segnala le svolte
│   ├── orchestratore.py          # Coordina i turni web di entrambi i regolamenti
│   ├── correzione.py             # Rettifiche confermate dal creatore in Ironsworn
│   ├── continuita.py             # Recupero delle variazioni di scena omesse
│   ├── cronaca.py                # Riepiloghi e messaggi da inviare
│   └── moduli.py                 # Caricamento PDF e verifica delle scansioni
├── memoria_narrativa.py          # Stato del mondo, schede PNG e continuità
├── ai_provider.py                # Configurazione e adattatori IA
├── web_py/
│   ├── web_main.py               # Core: configurazione, coordinamento, API e avvio server
│   ├── web_handler.py            # Handler HTTP, endpoint e asset statici
│   ├── web_utils.py              # JSON, parsing body, pulizia ANSI e cattura console
│   ├── web_characters.py         # Viste, validazione, personaggi, party e avventure
│   ├── web_actions.py            # Azioni, comandi slash, riposi, bottino e risposte DM
│   ├── web_auth.py               # Autenticazione, account e appartenenze
│   ├── web_sicurezza.py          # Sicurezza e robustezza delle richieste web
│   ├── web_suggestions.py        # Azioni proposte dal DM, separate dalla narrazione
│   └── web_character_creation.py # Funzioni per la creazione flessibile BECMI
├── templates/
│   └── index.html                # Template HTML dell'interfaccia web
├── css/
│   └── app.css                   # Stili e layout responsive
├── javascript/
│   └── app.js                    # Logica JavaScript dell'interfaccia web
├── IRONSWORN/                    # Motore e moduli Ironsworn
├── BECMI/                        # Motore e dati BECMI (incluse regole_aggiuntive.py
│                                 # e dati/bestiario_srd521.json)
├── dnd_fork.py                   # Motore BECMI, entry point CLI e modulo del web
├── db_backend.py                 # Backend SQLite locale / PostgreSQL remoto
├── rpg_core.py, character_state.py, session_engine.py,
│   character_creation.py, ai_gate.py
│                                 # Contratti condivisi, indipendenti dall'interfaccia
├── tools/                        # Script ausiliari (estrazione bestiario SRD)
├── moduli_pdf/, moduli_ironsworn_pdf/  # Moduli di avventura PDF per i due motori
├── tests/                        # Test pytest
├── backup/                       # Snapshot storici: solo consultazione, non eseguire
├── PROJECT_CONTEXT.md            # Documentazione architetturale
└── README.md                     # Questo file
```

### Architettura web e refactoring

Il refactoring in tre fasi separa le responsabilità del frontend e del backend, mantenendo il comando di avvio `python dnd_web.py`.

1. **Fase 1 — Separazione del frontend e dell'handler HTTP:** estrazione dell'HTML in `templates/index.html`, degli stili in `css/app.css` e della classe `WebHandler` in `web_py/web_handler.py`. Il JavaScript resta in `javascript/app.js`.
2. **Fase 2 — Modularizzazione delle utility e dei personaggi:** estrazione delle funzioni di supporto in `web_py/web_utils.py` e delle viste, della validazione e della costruzione dei dati di personaggi, party e avventure in `web_py/web_characters.py`.
3. **Fase 3 — Separazione delle azioni:** estrazione delle funzioni operative in `web_py/web_actions.py`, inclusi comandi slash, riposi, bottino, risposta del DM e dispatcher delle azioni.

Il core `web_py/web_main.py` configura le dipendenze condivise di `web_actions` e mantiene gli alias utilizzati dagli altri moduli. La classe `WebHandler` serve il template HTML caricato dal core. Il launcher `dnd_web.py` richiama `web_main.main()`, che costituisce la modalità documentata di avvio.

Per integrare il refactoring in una copia precedente, rispettare la struttura delle directory sopra indicata e conservare database, moduli BECMI/IRONSWORN, asset e `javascript/app.js`. Non sovrascrivere i dati persistenti.

---

## 🧪 Test e verifiche di regressione

Dalla root del repository, con le dipendenze di progetto e `pytest` installati:

```bash
python -m pytest tests/ -v
```

Per verificare in modo mirato la selezione del personaggio, il cambio motore BECMI/Ironsworn, la compatibilità dei salvataggi legacy e il layout responsive:

```bash
python -m pytest tests/test_web_actor_selection.py tests/test_web_engine_switch.py tests/test_web_responsive.py -v
```

I test browser richiedono un browser Chromium compatibile (ad esempio Google Chrome o Microsoft Edge). I test di integrazione web utilizzano sottoprocessi e directory temporanee per i dati di test.

### Verifica locale di ASIA 1.0 al passo 5

Con Python 3.14.10, `python -m pytest -q` ha completato 379 test e 89 sottotest senza errori. I test usano risposte IA simulate. Le prove sui PDF includono l’estrazione senza Poppler e un documento senza testo. Per ripeterle consulta le [verifiche di ASIA](AI_EVOLUZIONE.md#verifiche-di-asia).

L'unico warning è un `DeprecationWarning` proveniente da `google/genai/types.py:42`, relativo a `_UnionGenericAlias`, previsto per la rimozione in Python 3.17. Non ha causato fallimenti nella suite eseguita.

I test di regressione sono stati adeguati ai namespace introdotti dal refactoring: mock delle azioni in `web_actions`, iniezione HTML degli scenari browser in `web_handler.PAGE` e verifica del codice di uscita dello scenario Python esterno, dopo il controllo interno del risultato DOM. Le asserzioni funzionali JavaScript restano attive.


---

## Licenza e attribuzione

Le opzioni 5e e la tabella PE per grado di sfida riutilizzano materiale dello SRD 5.2.1 secondo CC BY 4.0. Le ricompense sono adattate a soglie e progressione BECMI e a un'attribuzione automatica da parte del motore. Attribuzione richiesta: This work includes material from the System Reference Document 5.2.1 ("SRD 5.2.1") by Wizards of the Coast LLC, available at https://www.dndbeyond.com/srd. The SRD 5.2.1 is licensed under the Creative Commons Attribution 4.0 International License, available at https://creativecommons.org/licenses/by/4.0/legalcode.

### Tabelle e avanzamento BECMI

Le tabelle degli slot del Mago, dell’Elfo e del Chierico, le otto abilità del Ladro e la matrice di attacco seguono la *Rules Cyclopedia* (capitoli 2 e 8). Per la verifica dei valori numerici sono state confrontate le trascrizioni [rc-sheets](https://github.com/itaiag/rc-sheets/tree/75da766a55f7e3354e095c388088f8089cdbb24e/data) e [becmi](https://github.com/snafuprinzip/becmi/tree/29051ab68774813835ced0baead82ad529bdc43e/classes). Per gli slot discordanti del Mago è stata usata la prima. Druido e Paladino mantengono le progressioni personalizzate. Il limite di un livello per avventura viene registrato dal primo avanzamento effettuato con questa versione.

### Ironsworn

Per correggere la partita seleziona il personaggio e invia `/correggi`. Anche una richiesta come `/dm modifica la memoria, sono già in viaggio verso Valle Scura, Salute a 3` apre il pannello. Verifica posizione, situazione, PNG presenti, Salute, Spirito e Slancio. Se cambia la posizione proposta, reinserisci i PNG che accompagnano il gruppo. Indica i valori finali. Una frase come «ho perso 2 punti» lascia la Salute invariata per evitare doppi addebiti.

Solo il creatore può confermare. Annullando, nulla cambia. La conferma aggiorna la memoria dell’avventura e gli eventuali valori della scheda, anche se il personaggio partecipa ad altre avventure. Il Regista preparerà un nuovo piano al prossimo turno narrativo. Controlla con `/memoria` e `/scheda`. Se un tiro, una scelta o una narrazione sono in sospeso, concludili prima della rettifica.

In **Paga il Prezzo**, se la tabella indica danno (60–68) o stress (69–76), scegli la gravità da 1 a 5 nel pannello. Il motore aggiorna la scheda e risolve il tiro di resistenza prima della narrazione. Puoi riaprire la scelta con `/sceltamossa` senza ritirare sulla tabella.

Le Provviste sono condivise dai personaggi vivi del gruppo. Se i vecchi valori divergono, fa fede il primo personaggio vivo nell’ordine del gruppo. A zero si segna Impreparato. Con ulteriori perdite ogni giocatore sceglie come compensarle nel pannello, riapribile con `/sceltamossa`. In una comunità usa `/mossa Soggiorna cuore` e scegli Equipaggiarsi per rimuovere Impreparato.

**Suggerimenti di ASIA sulle tracce.** Da 0 a 3 caselle il DM introduce ostacoli e incontri. Da 4 a 6 mostra indizi. Da 7 a 8 può suggerire la conclusione e da 9 a 10 la propone esplicitamente quando la scena lo consente. Puoi tentare il tiro prima da `/tracce`. Le soglie servono alla narrazione.

Nella cronaca scegli **Raggiungi la destinazione** per tirare i due dadi sfida oppure **Prosegui il viaggio** per esplorare senza tirare e senza aggiungere progresso. Puoi anche scrivere liberamente. Durante una sosta o uno scontro ASIA segue la scena locale. Con un successo forte o debole il motore aggiorna la posizione, con un fallimento scegli se continuare o abbandonare. Per un giuramento il DM valuta se hai mantenuto la promessa. Per porre fine allo scontro servono l’iniziativa e un successo forte nella mossa precedente.

Dal menu **Comandi → /mosse** puoi inviare una mossa per il personaggio selezionato. Se la mossa richiede una statistica, un grado o un valore, completa prima i campi accanto al nome. **Tracce** apre gli obiettivi e **Avanza** apre la finestra degli XP. Le mosse automatiche o prive di un comando dedicato mostrano una nota. I tiri manuali e le scelte dopo il tiro seguono lo stesso flusso dei comandi digitati.

Ogni abilità sbloccata con XP aggiunge un segno `+` al nome del vantaggio. Puoi scegliere le abilità in qualsiasi ordine. Con la terza abilità di **Arciere**, apri **Vantaggi e abilità → Arciere → Rifornisciti cacciando** o digita `/mossa rifornisciti cacciando`. Ottieni +1 al tiro con Ingegno e +1 Slancio con un successo forte o debole. Con Impreparato il pulsante resta visibile e indica come ripristinare le Provviste.

Alla partenza da una comunità con cui hai un legame puoi dichiararlo con `/mossa Intraprendi un Viaggio ingegno con-legame`. Il +1 vale per la prima tappa. Con l’iniziativa usa Colpisci, senza iniziativa usa Scontrati. Puoi finire la lotta da `/tracce` dopo un successo forte.

Il motore Ironsworn è basato su [Ironsworn](https://shawn-tomkin.itch.io/ironsworn), creato da **Shawn Tomkin**. Il contenuto dello SRD, il testo delle carte asset e le tabelle degli oracoli sono disponibili secondo la [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/). Il testo integrale del manuale e dei materiali di gioco è pubblicato secondo la [Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0)](https://creativecommons.org/licenses/by-nc-sa/4.0/). Queste licenze riguardano il testo. [Condizioni e attribuzione di Tomkin Press](https://tomkinpress.com/pages/licensing).

### Datasworn

Le descrizioni brevi degli asset nella creazione del personaggio sono traduzioni e adattamenti italiani delle carte di Shawn Tomkin, a partire dai dati Ironsworn Classic di Datasworn (CC BY 4.0).

[Datasworn](https://github.com/rsek/datasworn), mantenuto da **rsek**, è incluso come submodule in `vendor/datasworn`. La [documentazione della revisione usata](https://github.com/rsek/datasworn/blob/0e995ed485d7f6bf56e30342a4b91b8348282b4c/README.md#licensing) indica la [licenza MIT](https://opensource.org/license/mit) per gli schemi JSON, le definizioni dei tipi e gli strumenti interni. I contenuti di gioco seguono le licenze indicate nei rispettivi dati e nelle fonti. Il [ruleset Ironsworn Classic](https://github.com/rsek/datasworn/blob/0e995ed485d7f6bf56e30342a4b91b8348282b4c/datasworn/classic/classic.json), caricato dal motore, dichiara [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) e attribuisce il materiale a **Shawn Tomkin**.

Il progetto contiene adattamenti di meccaniche e testi originali; non riproduce testi, tabelle, illustrazioni, loghi o impaginazione di fonti non distribuite con licenza aperta compatibile. È indipendente e non affiliato né approvato dai titolari delle fonti.

## Sostieni il progetto

Puoi dare un contributo facoltativo per sostenere lo sviluppo e i costi di hosting di AI_RPG_web. L’app resta accessibile gratuitamente.

[Contribuisci con PayPal.Me (@Emanuele81an)](https://paypal.me/Emanuele81an)

[<img src="imgs/qrcode-paypal.webp" width="220" alt="QR code PayPal per sostenere AI_RPG_web">](https://paypal.me/Emanuele81an)
