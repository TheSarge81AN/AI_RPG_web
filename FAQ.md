# FAQ sulla sicurezza del Dungeon Master IA

Queste risposte riguardano il flusso web di BECMI e Ironsworn verificato alla revisione `bfe313d`. Le prove sono state eseguite in locale con SQLite, Chromium e Gemini simulato.

## Il testo libero può causare XSS nella cronaca?

Nella prova, i frammenti di markup inerte sono comparsi come testo, sia nei messaggi del giocatore sia nelle risposte del DM. Chromium non ha creato elementi HTML a partire da quei frammenti. Il frontend codifica il testo prima di inserirlo nella cronaca.

Durante la revisione, le risposte JSON includevano l’header `Content-Security-Policy`. La pagina HTML della chat era servita senza quell’header. La codifica del testo e la CSP sono due protezioni distinte.

[Guida OWASP alla prevenzione di XSS](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html)

## Come viene salvato il testo? È stato verificato il rischio di SQL injection?

Il testo di prova con apici e caratteri speciali è stato inviato tramite API, salvato in SQLite e riletto intatto. La revisione del codice ha confermato che l’inserimento della cronaca usa una query parametrizzata, con il messaggio passato come valore separato. La prova copre quel percorso su SQLite. L’esecuzione su PostgreSQL e sul sito live resta da verificare.

[Guida OWASP alla prevenzione di SQL injection](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html)

## Un prompt injection può cambiare lo stato di gioco?

- **BECMI.** Con un’azione ordinaria e una risposta Gemini simulata che proponeva una variazione dei punti ferita, il server ha accettato e salvato la variazione. Anche `/dm` e `/info` possono portare al salvataggio di correzioni proposte dal DM. Se un input riuscisse a indurre Gemini a produrre una risposta compatibile con le regole del server, alcune modifiche potrebbero quindi persistere.
- **Ironsworn.** Nel percorso narrativo verificato, le schede sono rimaste invariate e il server ha salvato la cronaca. Per i comandi di gioco, il motore calcola le modifiche prima di chiedere a Gemini di narrarne l’esito.

I test esistenti verificano anche il filtraggio di alcuni marcatori riservati. Il filtraggio riduce il rischio per quei marcatori. La capacità di un input reale di indurre la stessa risposta con Gemini live resta da verificare.

## Gemini può rispondere o agire fuori dal contesto del gioco?

**Rispondere fuori tema è possibile.** Con il client Gemini simulato è stato verificato che il server restituisce al giocatore anche una risposta fuori tema. Entrambi i motori possono fornire al modello dettagli riservati del modulo d’avventura. Le istruzioni nel prompt chiedono di tenerli riservati, ma la loro efficacia dipende dal comportamento del modello.

**Le operazioni esterne non sono esposte al modello nel flusso verificato.** La chiamata a Gemini genera testo senza registrare strumenti o funzioni per eseguire comandi di sistema, interrogare direttamente il database o inviare messaggi. La chiave API è passata al client per l’autenticazione, separatamente dal contenuto del prompt. Le modifiche allo stato di gioco dipendono da come l’applicazione interpreta e valida il testo restituito.

- [OWASP sul prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)
- [SDK Google Gen AI per Python](https://github.com/googleapis/python-genai)
