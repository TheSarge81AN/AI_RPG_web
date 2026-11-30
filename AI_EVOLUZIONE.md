# Evoluzione AI: DM non proattivo

## Obiettivo

Impedire al Dungeon Master AI di anticipare scelte del giocatore o di eseguire
meccaniche BECMI non giustificate dallo stato della scena.

## Architettura

`ai_gate.py` contiene le regole di autorizzazione delle meccaniche.  
`rpg_core.py` contiene i contratti condivisi per comandi, personaggi, avventure
e risposte del Dungeon Master AI.

Entrambi i moduli sono pensati per essere importati da `dnd_web.py` e, in futuro,
da `dnd_fork.py`, senza modificare direttamente i due entry point.

## Modulo AI gate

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

## Modulo condiviso

`rpg_core.py` standardizza:

- un solo comando canonico per intenzione;
- alias espliciti e documentati;
- normalizzazione di parentesi, spazi e maiuscole;
- ricerca del personaggio attivo o richiesto;
- validazione dei titoli delle avventure;
- validazione della risposta JSON del DM AI.

### Comandi canonici

| Intenzione | Comando | Alias |
|---|---|---|
| Inventario | `/inventario` | `/zaino`, `/equip` |
| Stato | `/stato` | `/scheda`, `/status` |
| Selezione personaggio | `/personaggio <nome>` | — |
| Elenco personaggi | `/personaggi` | `/pg` |
| Incantesimi | `/incantesimi` | `/magie` |
| Aiuto | `/aiuto` | `/help`, `/comandi` |

### Avventure

`rpg_core.valida_nuova_avventura()` normalizza il titolo e impedisce duplicati
confrontabili anche se cambiano maiuscole, spazi o parentesi.

### Risposta AI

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

1. Importare `ai_gate` e `rpg_core`.
2. Sostituire il contesto dadi fisso con `ai_gate.costruisci_contesto_dadi()`.
3. Passare al modello solo le meccaniche autorizzate.
4. Validare la risposta AI con `rpg_core.valida_risposta_ai()`.
5. Filtrare le meccaniche con `ai_gate.filtra_meccaniche()`.
6. Usare `rpg_core.risolvi_comando()` e `rpg_core.risolvi_personaggio()` nel parser.
7. Usare `rpg_core.valida_nuova_avventura()` prima della persistenza.

## Prompt da integrare

Inserire `ai_gate.PROMPT_DM` nel system prompt del Dungeon Master AI.

## Test

```bash
python -m pytest tests/test_ai_gate.py tests/test_rpg_core.py
```
