"""Contratto condiviso per stato, inventario e slot incantesimi del personaggio.

Il modulo è pensato per essere importato da `dnd_web.py` e, in futuro,
da `dnd_fork.py`, senza dipendere dall'interfaccia web o dal terminale.
"""

from __future__ import annotations

from typing import Any


CAMPI_OBBLIGATORI = (
    "nome",
    "classe",
    "livello",
    "pf_attuali",
    "pf_max",
)

CARATTERISTICHE = (
    "forza",
    "intelligenza",
    "saggezza",
    "destrezza",
    "costituzione",
    "carisma",
)


def normalizza_nome(valore: str | None) -> str:
    """Normalizza il nome del personaggio rimuovendo spazi e parentesi."""
    nome = (valore or "").strip()
    nome = nome.strip("[]")
    return " ".join(nome.split())


def valida_personaggio(personaggio: dict[str, Any]) -> tuple[bool, list[str]]:
    """Valida i campi minimi e la coerenza dei PF del personaggio."""
    errori: list[str] = []

    for campo in CAMPI_OBBLIGATORI:
        if campo not in personaggio or personaggio[campo] in (None, ""):
            errori.append(f"Campo obbligatorio mancante: {campo}.")

    nome = normalizza_nome(personaggio.get("nome"))
    if not nome:
        errori.append("Il nome del personaggio è obbligatorio.")

    try:
        livello = int(personaggio.get("livello", 0))
        if livello < 1:
            errori.append("Il livello deve essere almeno 1.")
    except (TypeError, ValueError):
        errori.append("Il livello deve essere un numero intero.")

    try:
        pf_attuali = int(personaggio.get("pf_attuali", 0))
        pf_max = int(personaggio.get("pf_max", 0))

        if pf_max < 0:
            errori.append("I PF massimi non possono essere negativi.")

        if pf_attuali < 0:
            errori.append("I PF attuali non possono essere negativi.")

        if pf_attuali > pf_max:
            errori.append("I PF attuali non possono superare i PF massimi.")
    except (TypeError, ValueError):
        errori.append("PF attuali e PF massimi devono essere numeri interi.")

    for caratteristica in CARATTERISTICHE:
        try:
            valore = int(personaggio.get(caratteristica, 0))
            if valore < 3 or valore > 18:
                errori.append(
                    f"{caratteristica.capitalize()} deve essere compresa tra 3 e 18."
                )
        except (TypeError, ValueError):
            errori.append(f"{caratteristica.capitalize()} deve essere un numero intero.")

    return not errori, errori


def contiene_oggetto(inventario: list[str], oggetto: str) -> bool:
    """Verifica la presenza di un oggetto, ignorando maiuscole e spazi."""
    oggetto_normale = normalizza_nome(oggetto).lower()
    return any(
        normalizza_nome(item).lower() == oggetto_normale
        for item in inventario or []
    )


def aggiungi_oggetto(
    inventario: list[str],
    oggetto: str,
) -> tuple[list[str], bool, str]:
    """Aggiunge un oggetto all'inventario, evitando duplicati esatti."""
    oggetto_normale = normalizza_nome(oggetto)

    if not oggetto_normale:
        return list(inventario or []), False, "L'oggetto da aggiungere è obbligatorio."

    inventario = list(inventario or [])

    if contiene_oggetto(inventario, oggetto_normale):
        return inventario, False, f"'{oggetto_normale}' è già presente nell'inventario."

    inventario.append(oggetto_normale)
    return inventario, True, f"'{oggetto_normale}' aggiunto all'inventario."


def rimuovi_oggetto(
    inventario: list[str],
    oggetto: str,
) -> tuple[list[str], bool, str]:
    """Rimuove la prima occorrenza di un oggetto dall'inventario."""
    oggetto_normale = normalizza_nome(oggetto)
    inventario = list(inventario or [])

    for indice, item in enumerate(inventario):
        if normalizza_nome(item).lower() == oggetto_normale.lower():
            rimosso = inventario.pop(indice)
            return inventario, True, f"'{rimosso}' rimosso dall'inventario."

    return inventario, False, f"'{oggetto_normale}' non è presente nell'inventario."


def valida_slot_incantesimi(
    slot_per_livello: dict[str, int],
    slot_usati: dict[str, int],
) -> tuple[bool, list[str]]:
    """Verifica che gli slot usati non superino quelli disponibili."""
    errori: list[str] = []

    for livello, usati in (slot_usati or {}).items():
        try:
            usati = int(usati)
        except (TypeError, ValueError):
            errori.append(f"Gli slot usati per il livello {livello} devono essere interi.")
            continue

        disponibili = int((slot_per_livello or {}).get(livello, 0))

        if usati < 0:
            errori.append(f"Gli slot usati per il livello {livello} non possono essere negativi.")

        if usati > disponibili:
            errori.append(
                f"Slot livello {livello}: usati {usati}, disponibili {disponibili}."
            )

    return not errori, errori


def slot_rimanenti(
    slot_per_livello: dict[str, int],
    slot_usati: dict[str, int],
) -> dict[str, int]:
    """Calcola gli slot incantesimi rimanenti per livello."""
    rimanenti: dict[str, int] = {}

    for livello, disponibili in (slot_per_livello or {}).items():
        usati = int((slot_usati or {}).get(livello, 0))
        rimanenti[str(livello)] = max(0, int(disponibili) - usati)

    return rimanenti


def stato_personaggio(personaggio: dict[str, Any]) -> dict[str, Any]:
    """Restituisce un riepilogo sicuro per UI e comandi `/stato`."""
    pf_attuali = int(personaggio.get("pf_attuali", 0))
    pf_max = int(personaggio.get("pf_max", 0))

    return {
        "nome": normalizza_nome(personaggio.get("nome")),
        "classe": personaggio.get("classe", ""),
        "livello": int(personaggio.get("livello", 0)),
        "pf_attuali": pf_attuali,
        "pf_max": pf_max,
        "pf_percentuale": round((pf_attuali / pf_max) * 100) if pf_max else 0,
        "ca": int(personaggio.get("ca", 0)),
        "inventario": list(personaggio.get("equip") or []),
        "incantesimi_memorizzati": list(
            personaggio.get("incantesimi_memorizzati") or []
        ),
        "slot_usati": dict(personaggio.get("slot_usati") or {}),
        "deceduto": bool(personaggio.get("deceduto", False)),
    }
