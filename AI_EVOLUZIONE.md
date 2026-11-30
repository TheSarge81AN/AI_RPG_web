# Evoluzione AI: DM non proattivo

## Obiettivo

Impedire al Dungeon Master AI di anticipare scelte del giocatore o di eseguire
meccaniche BECMI non giustificate dallo stato della scena.

## Regola fondamentale

L'AI può narrare, descrivere e proporre opzioni. Non può però eseguire tiri,
danni, reazioni mostri, morale, incontri o modifiche ai PF senza un'autorizzazione
esplicita del motore.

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

## Meccaniche autorizzate

| Meccanica | Condizione |
|---|---|
| Esplorazione | `esplorazione_attiva` è vero |
| Incontro | `incontro_possibile` è vero |
| Reazione mostri | Esistono mostri rilevati, l'incontro è attivo e la reazione non è già stata risolta |
| Morale mostri | Esistono mostri in combattimento e il morale è applicabile |
| Attacco/danno | Il combattimento è attivo |
| Incantesimo | È stato selezionato un incantesimo valido |

## Integrazione in `dnd_fork.py`

1. Sostituire il contesto dadi fisso con `ai_gate.costruisci_contesto_dadi()`.
2. Passare al modello solo `meccaniche_disponibili`, calcolate con `ai_gate`.
3. Analizzare la risposta AI come JSON strutturato.
4. Filtrare `meccaniche_richieste` con `ai_gate.filtra_meccaniche()`.
5. Se sono presenti richieste rifiutate, usare `ai_gate.messaggio_fallback()`.
6. Aggiornare lo stato di scena solo dopo la validazione dell'azione del giocatore.

## Esempio di risposta AI

```json
{
  "narrazione": "La porta si apre su un corridoio buio. Dal fondo arriva un rumore metallico.",
  "azione_richiesta": "attendi_istruzioni",
  "meccaniche_richieste": [],
  "aggiornamenti_stato": {},
  "domanda_al_giocatore": "Cosa fai?"
}
```

## Prompt da integrare

Inserire `ai_gate.PROMPT_DM` nel system prompt del Dungeon Master AI.

## Test

```bash
python -m pytest tests/test_ai_gate.py
```
