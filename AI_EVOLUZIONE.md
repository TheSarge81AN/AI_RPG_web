# Evoluzione di ASIA

**ASIA 1.0** significa Agente di Supervisione Immersività e Avventura. L’orchestratore viene eseguito nello stesso processo dell’applicazione web. Per configurare il provider consulta il [README](README.md#motore-narrativo-web).

## Avanzamento

| Passo | Stato | Risultato |
| --- | --- | --- |
| 1 | Completato | [PR #20](https://github.com/TheSarge81AN/AI_RPG_web/pull/20) integrata in `Ver_2.0` |
| 2 | Completato | Ramo `ASIA-1.0` creato dal commit `9b6274a` |
| 3 | Implementato e provato in locale | Orchestratore condiviso tra BECMI e Ironsworn |
| 4 | Implementato e provato in locale | Regista per la pianificazione dell’arco narrativo e Narratore per le scene |
| 5 | Completato in locale con provider simulato | Revisione congiunta e test dei due agenti |
| 6 | Previsto | Pubblicazione e prova sul servizio distribuito |

## Mappa del repository

Le frecce indicano come collaborano i componenti principali. ASIA coordina il percorso web. L’avvio da terminale BECMI segue un percorso separato.

```mermaid
flowchart TD
    UI["templates/ · javascript/ · css/"] --> WEB["dnd_web.py → web_py/"]
    CLI["dnd_fork.py · terminale"] --> B["BECMI/"]
    WEB --> B
    WEB --> I["IRONSWORN/"]
    WEB --> DB["db_backend.py · SQLite o PostgreSQL"]
    WEB --> O["ASIA/orchestratore.py"]
    PDF["moduli_pdf/ · moduli_ironsworn_pdf/"] --> M["ASIA/moduli.py"]
    M --> O
    O --> C["ASIA/cronaca.py"]
    O --> E["ASIA/correzione.py"]
    E --> MEM
    O --> R["ASIA/regista.py"]
    O --> N["ASIA/narratore.py"]
    O --> V["ASIA/continuita.py"]
    V --> MEM
    V --> IA
    R --> MEM["memoria_narrativa.py"]
    N --> MEM
    C --> IA["Generazione IA · ai_provider.py"]
    R --> IA
    N --> IA
```

Per trovare un intervento nel codice, parti da [web_py](web_py/) per comandi, permessi e salvataggi, da [ASIA](ASIA/) per la costruzione della scena e da [tests](tests/) per le verifiche di regressione.

## Flusso di un turno web

```mermaid
flowchart TD
    A["Richiesta e verifica accesso"] --> B["Carica la singola avventura e applica il regolamento"]
    B --> Q{"Rettifica Ironsworn?"}
    Q -->|Sì| J["Mostra anteprima al creatore"]
    J -->|Conferma valida| L["Salva memoria, scheda e cronaca insieme e azzera il piano"]
    Q -->|No| D{"Serve la narrazione?"}
    D -->|No| UI["Risultato locale o scelta nel drawer"]
    UI -->|Scelta confermata| A
    D -->|Sì| C["Prepara modulo e riepilogo se dovuto"]
    C --> T{"Domanda o ripresa?"}
    T -->|Sì| N["Narratore"]
    T -->|No| H["Controlla la cronaca recente se la memoria va ricostruita"]
    H --> P{"Piano da creare o aggiornare?"}
    P -->|No| S["Solo indicazioni di scena"]
    P -->|Sì| R["Regista"]
    R -->|Piano valido| S
    R -->|Errore o attesa| N
    S --> N
    N --> V{"Verifica risposta e memoria"}
    V -->|Errore recuperabile e tentativi disponibili| X["Rigenera solo la scena"]
    X --> V
    V -->|Errore definitivo| F["Conserva lo stato narrativo precedente"]
    V -->|Risposta valida| K["Verifica eventuali omissioni nella scena di gioco"]
    K --> G["Salva cronaca, diagnostica e aggiornamenti ammessi"]
    G --> U["Mostra la risposta al giocatore"]
```

Una domanda fuori gioco salta l’aggiornamento della memoria strutturata. Una ripresa riutilizza l’esito registrato. Il server può quindi conservare un tiro anche quando la narrazione non riesce.

## Come si svolge un turno

Il server identifica l’avventura e verifica i permessi. Il motore del regolamento risolve le meccaniche e le eventuali scelte del giocatore. Quando serve una risposta narrativa, il server passa il turno a [Orchestratore.esegui](ASIA/orchestratore.py).

| Turno | Comportamento |
| --- | --- |
| `INIZIO` | Apre la scena secondo il modulo scelto, lo scenario o lo spunto degli oracoli Ironsworn. |
| `AZIONE` | Usa l’ultima azione, il contesto della partita e le istruzioni del regolamento. |
| `ESITO` | Chiede al DM di rispettare l’esito registrato e le decisioni già prese. |
| `RIPRESA` | Riutilizza l’ultimo esito Ironsworn in sospeso senza ritirare i dadi. |
| `CORREZIONE` | Il creatore conferma una rettifica Ironsworn nel pannello. Il server ricontrolla i permessi e la versione della partita, poi salva senza chiamare il provider. |
| `DOMANDA` | Risponde a `/dm` o `/info` e scarta gli aggiornamenti della memoria strutturata. La domanda e la risposta restano nella cronaca. |

[La cronaca](ASIA/cronaca.py) aggiorna il riepilogo prima di preparare il contesto del turno. Dopo un riepilogo automatico può conservare fino a otto messaggi già riassunti, entro 12.000 caratteri. Così una risposta come «la seconda» può ancora riferirsi alle alternative offerte nella scena precedente.

[La memoria](memoria_narrativa.py) seleziona i fatti pertinenti e verifica le variazioni proposte. Per una contraddizione ammette una riscrittura. In Ironsworn, se il turno è già registrato e attende la narrazione, ASIA può generare la scena fino a tre volte in totale per richiesta. Se il primo tentativo supera il tempo di attesa o produce una scena vuota, ASIA riprova una volta. Eventuali ulteriori tentativi richiedono una contraddizione. Il recupero automatico riutilizza la regia senza eseguire di nuovo l’azione. L’orchestratore trasferisce alla partita il riepilogo e la memoria aggiornati solo dopo una risposta valida. Il server gestisce il salvataggio e gli effetti di gioco. Un errore del provider può lasciare un tiro già registrato in attesa di narrazione.

### Soste durante il viaggio

Durante un viaggio Ironsworn, `mondo.luogo` conserva il percorso, `mondo.sosta` indica il sito temporaneo e `mondo.situazione` descrive l’azione e il suo scopo. Il Narratore può aggiornare lo scontro senza cambiare la meta. Se propone un dettaglio locale come nuovo luogo senza spiegare lo spostamento, il controllo conserva il percorso e verifica le altre variazioni. Il riconoscimento automatico si applica ai turni in sospeso con posizione «In viaggio verso …». Un arrivo alla meta o un cambio verso un luogo già censito richiede ancora una transizione. Alla ripartenza il modello invia `{"mondo":{"sosta":null}}`. Un cambio di luogo confermato rimuove la vecchia sosta salvo indicazione di una nuova.

### Decisioni sulle tracce Ironsworn

Il [modulo decisioni](ASIA/decisioni.py) comunica al Regista la fascia di progresso e al Narratore le tracce proponibili per il personaggio. Le soglie 4, 7 e 9 cambiano il tono della scena. Una sosta o uno scontro interrompe le proposte di arrivo. Il Narratore valuta i giuramenti e può indicare una sola conclusione. Senza una proposta esplicita il server suggerisce solo una destinazione pertinente o un combattimento univoco. Costi e altre proposte del DM hanno precedenza.

```mermaid
flowchart TD
    A[Scena e tracce] --> B[Regista e Narratore]
    B --> C{Proposta valida per la scena?}
    C -->|No| D[Azione libera]
    C -->|Sì| E[Due pulsanti nella cronaca]
    E -->|Prosegui| F[Azione narrativa senza tiro]
    E -->|Concludi| G[Verifica scena, attore, traccia e progresso]
    G --> H[Tiro di progresso e scelte del regolamento]
    H --> I[Salvataggio degli effetti e narrazione]
```

Per un viaggio riuscito la posizione viene registrata con il tiro, anche mentre si attende la scelta del beneficio. La ripresa della narrazione conserva l’esito. Le proposte scadono quando cambia la scena o il progresso e il server rivaluta permessi e iniziativa ad ogni invio.

## Regista e Narratore

Il [Regista](ASIA/regista.py) prepara un piano riservato all’apertura o al primo turno narrativo di un salvataggio precedente. Considera il modulo, i riepiloghi, la memoria pertinente, i giuramenti e fino a dodici messaggi recenti. Distingue il conflitto in corso dagli sviluppi possibili. Per esempio, se il gruppo si allea con un rivale, il piano può cambiare senza registrare come avvenuta la battaglia inizialmente prevista.

Il [Narratore](ASIA/narratore.py) riceve dal piano solo lo spunto, la tensione della scena e gli indizi con le condizioni per rivelarli. Interpreta i PNG e descrive le conseguenze in italiano. Può segnalare una svolta con una riga interna `[SVOLTA]`, rimossa prima di mostrare la risposta. In caso di riscrittura conta solo il segnale dell’ultima risposta.

ASIA riusa le indicazioni finché restano invariati luogo confermato, gruppo, presenze, relazioni dei PNG, fazioni, eventi, indizi, obiettivi, conseguenze, viaggi aperti, elenco ed esiti dei giuramenti e copertura del riepilogo automatico. Una svolta richiede una nuova pianificazione al turno narrativo successivo. Anche la modifica del riepilogo manuale con `/riassunto testo` azzera il piano. Le domande fuori gioco e le riprese di esiti sospesi saltano la pianificazione.

La nuova regia entra nel salvataggio solo dopo una risposta valida del Narratore. Se il Regista fallisce o produce un piano non valido, il Narratore prosegue senza indicazioni di regia. ASIA conserva l’eventuale piano precedente e attende dieci messaggi prima di riprovare se il contesto rimane invariato. Un cambiamento rilevante consente di riprovare subito.

## Diagnostica e continuità

Per ogni avventura, `stato_dungeon_json.asia_diagnostica` conserva gli ultimi 20 turni conclusi. Ogni voce indica la posizione nella cronaca locale, il tipo di turno, l’esito della pianificazione, la revisione del piano, il passaggio dal Narratore, la svolta e i controlli sulla memoria. I log del server registrano gli errori con identificativo dell’avventura e tipo di eccezione. Il registro esclude testi, segreti e credenziali.

Il primo turno ordinario di un salvataggio con regia precedente alla diagnostica controlla fino a otto scene negli ultimi venti messaggi, escludendo le domande fuori gioco. Prima della regia, ASIA può chiedere al provider di ricostruire posizione, presenti e conseguenze. Dopo la narrazione verifica anche gli esiti di viaggio e perdita di fiducia e alcune espressioni italiane associate a spostamenti, presenze e alleanze. Una semplice intenzione di viaggio non autorizza lo spostamento del gruppo.

Ogni verifica può richiedere una chiamata aggiuntiva quando manca un aggiornamento. Il recupero usa gli stessi controlli di coerenza della memoria e non ripete le mosse. Se fallisce, ASIA conserva la scena, segna la memoria come `incompleta` e ritenta dalla cronaca recente. La rilevazione linguistica è parziale e il provider può omettere fatti. Controlla il risultato con `/memoria`.

Le richieste esplicite di rettifica in Ironsworn passano per `/correggi` o per il riconoscimento di alcune formule in `/dm` e `/info`. Il pannello mostra una proposta modificabile. L’operazione `correggi` dell’endpoint di modifica personaggio usa i blocchi delle avventure coinvolte. Una conferma duplicata o superata viene respinta. La cronaca riporta i campi salvati e il registro ASIA indica che il piano deve essere rigenerato.

Le azioni libere Ironsworn vengono registrate insieme alla richiesta di narrazione. Dopo un errore il giocatore può riprendere anche dopo un ricaricamento senza duplicare l’azione. Gli esiti già risolti seguono il percorso di ripresa senza nuovi tiri.

Le domande fuori gioco vengono salvate insieme alla risposta. Se una narrazione di Ironsworn è in sospeso, prima usa `/riprendi` per risolverla.

## Avventure da PDF

[Il caricatore](ASIA/moduli.py) verifica il file selezionato nella cartella del regolamento. Se manca, la creazione si ferma. La scena iniziale BECMI segue il PDF scelto anche quando il gioco ha uno scenario predefinito.

- **PDF con testo**. Il server conserva nel database fino a 180.000 caratteri estratti. Il testo è un riferimento riservato per il DM.
- **PDF senza testo estraibile**. Gemini riceve il file come allegato, fino a 18 MB. Il salvataggio conserva il percorso assoluto. Quando si migra il server occorre mantenere disponibile il file allo stesso percorso. Il client web riceve il solo nome del file.

## Verifiche di ASIA

Dalla radice del repository, con le dipendenze installate e pytest disponibile, esegui

```bash
python -m pytest -q tests/test_asia.py tests/test_agenti_asia.py tests/test_continuita_narrativa.py tests/test_memoria_narrativa.py tests/test_ironsworn_web.py tests/test_web_ricompense.py tests/test_web_actor_selection.py
```

Le prove coprono la revisione del piano, la gestione delle svolte, l’isolamento fra partite simultanee, riepilogo alla soglia, errori del provider, ripresa, riservatezza delle schede, compatibilità dei PDF e ricompense BECMI. Il provider è simulato. La qualità della narrazione richiede una prova di gioco.

### Revisione del passo 5

La suite completa ha superato 379 test e 89 sottotest. I casi riproducibili in [test_agenti_asia.py](tests/test_agenti_asia.py) includono le seguenti verifiche.

| Scenario | Risultato verificato |
| --- | --- |
| Da Skerry a Voldir senza segnale di svolta | Con entrambi i regolamenti il cambio di luogo registrato sostituisce le indicazioni della spiaggia con quelle della dogana. Un favore dovuto al custode aggiorna ancora il piano. |
| Avventura con modulo esterno e 301 messaggi | La seconda sintesi integra la prima e copre fino al messaggio 300. Il Regista riceve il modulo e il Narratore tiene conto della nuova sintesi. Il messaggio 301 resta da risolvere. |
| Due spostamenti incoerenti consecutivi senza turno Ironsworn in sospeso | Dopo una sola riscrittura il turno restituisce un errore e mantiene piano e memoria precedenti. |

Per la prova sul servizio del passo 6, confrontare due partite con lo stesso nome di PNG e indizi diversi. In una partita proporre un’alleanza inattesa, cambiare luogo, salvare e riaprire. Verificare che il PNG ricordi l’accordo, che il DM rispetti l’ambientazione del modulo e che nessun indizio passi da una partita all’altra.

## Note sul DM non proattivo

### Obiettivo

Impedire al Dungeon Master AI di anticipare scelte del giocatore o di eseguire
meccaniche BECMI non giustificate dallo stato della scena.

### Architettura

- `ai_gate.py`: autorizzazione delle meccaniche BECMI e stato della scena.
- `rpg_core.py`: contratti condivisi per comandi, personaggi, avventure e risposte DM AI.
- `character_state.py`: contratto condiviso per stato, inventario e slot incantesimi.
- `session_engine.py`: ciclo a turni, azioni del giocatore e integrazione con la risposta AI.
- `character_creation.py`: generazione BECMI flessibile con 3d6 e assegnazione libera.
- `web_py/web_character_creation.py`: contratto web per la creazione flessibile BECMI.

I moduli sono pensati per essere importati da `dnd_web.py` e, in futuro,
da `dnd_fork.py`, senza modificare direttamente i due entry point.

## Creazione personaggio BECMI flessibile

`character_creation.py` implementa la modalità **BECMI flessibile**:

1. Genera sei tiri 3d6.
2. Mostra i risultati al giocatore.
3. Permette di assegnare liberamente ogni risultato a una caratteristica.
4. Valida che ogni caratteristica riceva un tiro disponibile.
5. Valida che ogni valore sia compreso tra 3 e 18.
6. Applica l'assegnazione solo se è completa e valida.

## Integrazione web della creazione BECMI

Il server espone `/api/character/roll` e applica i risultati con `applica_tiri_becmi_web` durante la creazione. Le funzioni si trovano in [web_character_creation.py](web_py/web_character_creation.py). Le regole di creazione restano separate dalla generazione delle scene.

## Test

```bash
python -m pytest tests/test_ai_gate.py tests/test_rpg_core.py tests/test_character_state.py tests/test_session_engine.py tests/test_character_creation.py tests/test_web_character_creation.py
```
