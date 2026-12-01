# Evoluzione AI: DM non proattivo

## Obiettivo

Impedire al Dungeon Master AI di anticipare scelte del giocatore o di eseguire
meccaniche BECMI non giustificate dallo stato della scena.

## Architettura

- `ai_gate.py`: autorizzazione delle meccaniche BECMI e stato della scena.
- `rpg_core.py`: contratti condivisi per comandi, personaggi, avventure e risposte DM AI.
- `character_state.py`: contratto condiviso per stato, inventario e slot incantesimi.
- `session_engine.py`: ciclo a turni, azioni del giocatore e integrazione con la risposta AI.
- `character_creation.py`: generazione BECMI flessibile con 3d6 e assegnazione libera.
- `web_character_creation.py`: contratto web per la creazione flessibile BECMI.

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

## Contratto web

`web_character_creation.py` espone:

- `genera_tiri_becmi_web()`
- `valida_assegnazione_web(payload)`
- `crea_personaggio_web(payload)`

Queste funzioni sono pronte per essere collegate agli endpoint di `dnd_web.py`
quando sarà disponibile la versione integrale del file.

Il DM AI dovrà restituire un JSON con questa forma:

Il pulsante **Scegli personaggio** non deve essere disattivato durante
l'avventura, perché nuovi PG possono unirsi alla sessione.

## Integrazione futura

Quando sarà disponibile una versione completa e non troncata di `dnd_web.py`:

1. Importare `web_character_creation`.
2. Aggiungere un endpoint per `genera_tiri_becmi_web()`.
3. Aggiungere un endpoint per `valida_assegnazione_web()`.
4. Aggiungere un endpoint per `crea_personaggio_web()`.
5. Collegare la UI di creazione personaggio a questi endpoint.
6. Mantenere il pulsante **Scegli personaggio** sempre attivo.

## Test

```bash
python -m pytest tests/test_ai_gate.py tests/test_rpg_core.py tests/test_character_state.py tests/test_session_engine.py tests/test_character_creation.py tests/test_web_character_creation.py
```
