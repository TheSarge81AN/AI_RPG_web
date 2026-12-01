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

Le caratteristiche sono:

- Forza
- Intelligenza
- Saggezza
- Costituzione
- Destrezza
- Carisma

Il metodo viene registrato nel personaggio come:

```text
becmi_flessibile_3d6
```

## Pulsante scegli personaggio

Il pulsante **Scegli personaggio** non deve essere disattivato durante
l'avventura, perché nuovi PG possono unirsi alla sessione.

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

1. Importare `ai_gate`, `rpg_core`, `character_state`, `session_engine` e `character_creation`.
2. Creare la sessione con `session_engine.nuova_sessione()`.
3. Usare `session_engine.opzioni_disponibili()` per UI e prompt.
4. Validare le azioni con `session_engine.valida_azione()`.
5. Applicare le azioni con `session_engine.applica_azione()`.
6. Passare al modello solo `session_engine.meccaniche_disponibili()`.
7. Elaborare la risposta con `session_engine.elabora_risposta_ai()`.
8. Usare `character_state.valida_personaggio()` alla creazione e dopo le modifiche.
9. Usare `character_state.stato_personaggio()` per schede, comandi e UI.
10. Usare `character_state.valida_slot_incantesimi()` e `slot_rimanenti()` per incantesimi.
11. Usare `character_creation.genera_tiri_becmi()` e `applica_assegnazione()` per la creazione.
12. Usare `rpg_core.valida_nuova_avventura()` prima della persistenza.

## Test

```bash
python -m pytest tests/test_ai_gate.py tests/test_rpg_core.py tests/test_character_state.py tests/test_session_engine.py tests/test_character_creation.py
```
