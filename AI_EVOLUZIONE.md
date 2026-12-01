# Evoluzione AI: DM non proattivo

## Obiettivo

Impedire al Dungeon Master AI di anticipare scelte del giocatore o di eseguire
meccaniche BECMI non giustificate dallo stato della scena.

## Architettura

- `ai_gate.py`: autorizzazione delle meccaniche BECMI e stato della scena.
- `rpg_core.py`: contratti condivisi per comandi, personaggi, avventure e risposte DM AI.
- `character_state.py`: contratto condiviso per stato, inventario e slot incantesimi.
- `session_engine.py`: ciclo a turni, azioni del giocatore e integrazione con la risposta AI.

I moduli sono pensati per essere importati da `dnd_web.py` e, in futuro,
da `dnd_fork.py`, senza modificare direttamente i due entry point.

## Ciclo di gioco

1. Il motore espone le azioni disponibili al giocatore.
2. Il giocatore dichiara un'azione.
3. `session_engine.applica_azione()` valida l'azione e aggiorna il turno.
4. Il DM AI riceve solo le meccaniche autorizzate dallo stato di scena.
5. La risposta AI viene validata con `rpg_core.valida_risposta_ai()`.
6. Le meccaniche richieste vengono filtrate con `ai_gate.filtra_meccaniche()`.
7. Solo i campi di stato autorizzati possono essere aggiornati.
8. Il controllo torna sempre al giocatore.

## Azioni

Azioni sempre disponibili:

- `attendi`
- `esamina`
- `parla`
- `inventario`
- `stato`
- `aiuto`

Azioni condizionali:

| Azione | Condizione |
|---|---|
| `avanza` | Esplorazione attiva |
| `attacca` | Combattimento attivo |
| `difendi` | Combattimento attivo |
| `lancia_incantesimo` | Il personaggio ha incantesimi memorizzati |
| `usa_oggetto` | Il personaggio ha oggetti nell'inventario |

## Stato di scena

`ai_gate.nuova_scena()` definisce lo stato minimo necessario:

- luogo e illuminazione;
- mostri presenti e mostri effettivamente rilevati;
- incontro attivo o possibile;
- combattimento attivo;
- esplorazione attiva;
- morale applicabile;
- reazione già risolta;
- incantesimo selezionato.

| Meccanica | Condizione |
|---|---|
| Esplorazione | `esplorazione_attiva` è vero |
| Incontro | `incontro_possibile` è vero |
| Reazione mostri | Esistono mostri rilevati, l'incontro è attivo e la reazione non è già stata risolta |
| Morale mostri | Esistono mostri in combattimento e il morale è applicabile |
| Attacco/danno | Il combattimento è attivo |
| Incantesimo | È stato selezionato un incantesimo valido |

## Risposta AI

Il DM AI dovrà restituire un JSON con questa forma:

```json
{
  "narrazione": "La porta si apre su un corridoio buio.",
  "azione_richiesta": "attendi_istruzioni",
  "meccaniche_richieste": [],
  "aggiornamenti_stato": {},
  "domanda_al_giocatore": "Cosa fai?"
}
```

## Integrazione futura

Quando sarà disponibile una versione completa e non troncata di `dnd_web.py`:

1. Importare `ai_gate`, `rpg_core`, `character_state` e `session_engine`.
2. Creare la sessione con `session_engine.nuova_sessione()`.
3. Usare `session_engine.opzioni_disponibili()` per UI e prompt.
4. Validare le azioni con `session_engine.valida_azione()`.
5. Applicare le azioni con `session_engine.applica_azione()`.
6. Passare al modello solo `session_engine.meccaniche_disponibili()`.
7. Elaborare la risposta con `session_engine.elabora_risposta_ai()`.
8. Usare `session_engine.riepilogo_sessione()` per UI, comandi e stato.

## Test

```bash
python -m pytest tests/test_ai_gate.py tests/test_rpg_core.py tests/test_character_state.py tests/test_session_engine.py
```
