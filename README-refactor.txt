Refactoring DnD WEB - fase 3

File inclusi (fase 1 + fase 2):
- dnd_web.py: core di coordinamento, configurazione, API e launcher compatibile.
- web_handler.py: classe HTTP separata.
- web_utils.py: funzioni utility JSON, parsing body, pulizia ANSI e cattura output console.
- web_characters.py: viste, validazione e costruzione dati relativi ai personaggi, party e avventure.
- web_actions.py: gestione azioni, comandi slash, riposi, bottino, risposta DM e dispatcher delle azioni.
- main.py: launcher alternativo.
- templates/index.html e css/app.css: frontend estratto.

Per applicare, integra questi file nella root del progetto mantenendo gli altri file e asset.
Non sovrascrivere database, moduli BECMI/IRONSWORN, asset o javascript/app.js.

Verifiche: py_compile per i file Python. Non è stato eseguito un test end-to-end perché
non è disponibile l'intero progetto con tutti i moduli e asset importati.

Fase 3: estratte le funzioni operative in web_actions.py. I riferimenti condivisi sono
configurati dal core; gli alias pubblici restano in dnd_web.py per compatibilità.

Fase 3: estratte le funzioni operative in web_actions.py. I riferimenti condivisi sono configurati dal core; gli alias pubblici restano in dnd_web.py.
