"""Gate delle meccaniche BECMI richieste dal Dungeon Master AI.

Obiettivo: impedire all'AI di eseguire o anticipare tiri, reazioni, morale,
incontri e danni quando lo stato della scena non li rende possibili.
"""

from __future__ import annotations

from typing import Any, Callable


MeccanicaCheck = Callable[[dict[str, Any]], bool]


DEFAULT_SCENA: dict[str, Any] = {
    "luogo": "",
    "illuminazione": "sconosciuta",
    "mostri_presenti": [],
    "mostri_rilevati": [],
    "incontro_attivo": False,
    "incontro_possibile": False,
    "combattimento_attivo": False,
    "esplorazione_attiva": False,
    "morale_applicabile": False,
    "reazione_gia_risolta": False,
    "incantesimo_selezionato": None,
    "azioni_pendenti": [],
    "ultimo_evento": "nessuno",
}


def _reazione_mostri_disponibile(scena: dict[str, Any]) -> bool:
    return bool(
        scena.get("mostri_rilevati")
        and scena.get("incontro_attivo")
        and not scena.get("reazione_gia_risolta")
    )


def _morale_mostri_disponibile(scena: dict[str, Any]) -> bool:
    return bool(
        scena.get("mostri_in_combattimento")
        and scena.get("morale_applicabile")
    )


MECCANICHE_BECMI: dict[str, MeccanicaCheck] = {
    "esplorazione": lambda scena: bool(scena.get("esplorazione_attiva")),
    "incontro": lambda scena: bool(scena.get("incontro_possibile")),
    "reazione_mostri": _reazione_mostri_disponibile,
    "morale_mostri": _morale_mostri_disponibile,
    "attacco": lambda scena: bool(scena.get("combattimento_attivo")),
    "danno": lambda scena: bool(scena.get("combattimento_attivo")),
    "incantesimo": lambda scena: bool(scena.get("incantesimo_selezionato")),
}


def nuova_scena(**override: Any) -> dict[str, Any]:
    """Restituisce uno stato di scena valido con eventuali override."""
    scena = dict(DEFAULT_SCENA)
    scena.update(override)
    return scena


def abilita_meccanica(tipo: str, scena: dict[str, Any]) -> bool:
    """Verifica se una meccanica BECMI può essere eseguita nella scena."""
    controllo = MECCANICHE_BECMI.get((tipo or "").strip().lower())
    return bool(controllo and controllo(scena))


def filtra_meccaniche(
    richieste: list[dict[str, Any]] | None,
    scena: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Separa le richieste AI autorizzate da quelle non consentite."""
    valide: list[dict[str, Any]] = []
    rifiutate: list[dict[str, Any]] = []

    for richiesta in richieste or []:
        tipo = str(richiesta.get("tipo", "")).strip().lower()
        if abilita_meccanica(tipo, scena):
            valide.append(richiesta)
        else:
            rifiutate.append({**richiesta, "tipo": tipo})

    return valide, rifiutate


def costruisci_contesto_dadi(scena: dict[str, Any], dadi: dict[str, Any]) -> str:
    """Costruisce un contesto dadi contenente solo meccaniche pertinenti."""
    parti: list[str] = []

    if abilita_meccanica("esplorazione", scena):
        parti.append(f"Esplorazione 1d6: {dadi.get('d6_espl', '')}")

    if abilita_meccanica("incontro", scena):
        parti.append(f"Incontro 1d6: {dadi.get('d6_inc', '')}")

    if abilita_meccanica("reazione_mostri", scena):
        parti.append(
            f"Reazione Mostri 2d6: {dadi.get('reazione_2d6', '')} "
            f"({dadi.get('reazione_desc', '')})"
        )

    if abilita_meccanica("morale_mostri", scena):
        parti.append(f"Morale Mostri 2d6: {dadi.get('morale_2d6', '')}")

    if abilita_meccanica("attacco", scena):
        parti.append(
            f"Danni 1d8: {dadi.get('d8', '')}, 1d6: {dadi.get('d6_a', '')}, "
            f"1d4: {dadi.get('d4', '')} | DM 1d20: {dadi.get('d20_dm', '')} | "
            f"d%: {dadi.get('d100', '')}"
        )

    return " | ".join(parti)


def messaggio_fallback(richieste_rifiutate: list[dict[str, Any]]) -> str:
    """Messaggio neutro quando l'AI richiede meccaniche non disponibili."""
    if not richieste_rifiutate:
        return ""

    tipi = ", ".join(
        sorted({str(item.get("tipo", "sconosciuta")) for item in richieste_rifiutate})
    )
    return (
        f"Non è ancora possibile determinare l'esito di: {tipi}, "
        "nella situazione attuale. Cosa fa il tuo personaggio?"
    )


PROMPT_DM = """Sei il Dungeon Master. Segui rigorosamente queste regole:

1. NON agire al posto del giocatore e non scegliere, dichiarare o completare
   azioni del personaggio.
2. NON eseguire tiri, danni, salvataggi, reazioni mostri, morale o incontri
   se non sono elencati in "meccaniche_disponibili".
3. Se una meccanica non è disponibile, non menzionarla, non simularla e non
   inventarne il risultato.
4. Usa solo le informazioni presenti nello stato di scena e nella percezione
   del personaggio.
5. Termina ogni risposta con una domanda oppure con un elenco di opzioni.
6. Non avanzare il tempo e non introdurre eventi senza un'azione dichiarata
   dal giocatore o un evento autorizzato dal motore.
"""
