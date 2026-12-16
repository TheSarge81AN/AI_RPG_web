"""Creazione personaggio BECMI flessibile: 3d6 con assegnazione libera.

Il modulo è pensato per essere importato da `dnd_web.py` e, in futuro,
da `dnd_fork.py`, senza dipendere dall'interfaccia web o dal terminale.

Regola: si generano sei tiri 3d6 e il giocatore li assegna liberamente alle
sei caratteristiche. Non viene disattivato il pulsante "scegli personaggio",
perché durante l'avventura potrebbero unirsi nuovi PG.
"""

from __future__ import annotations

import random
from typing import Any, Callable


CARATTERISTICHE = (
    "forza",
    "intelligenza",
    "saggezza",
    "destrezza",
    "costituzione",
    "carisma",
)


Roller = Callable[[], int]


def tira_3d6(roller: Roller | None = None) -> int:
    """Lancia 3d6 e restituisce la somma."""
    dado = roller or (lambda: random.randint(1, 6))
    return sum(dado() for _ in range(3))


def genera_tiri_becmi(roller: Roller | None = None) -> list[int]:
    """Genera sei tiri 3d6 per le caratteristiche BECMI."""
    return [tira_3d6(roller) for _ in range(6)]


def valida_assegnazione(
    tiri: list[int] | None,
    assegnazione: dict[str, int] | None,
) -> tuple[bool, list[str]]:
    """Valida l'assegnazione libera dei sei tiri alle caratteristiche."""
    errori: list[str] = []
    tiri = list(tiri or [])
    assegnazione = dict(assegnazione or {})

    if len(tiri) != 6:
        errori.append("Servono esattamente 6 tiri 3d6.")

    if set(assegnazione) != set(CARATTERISTICHE):
        mancanti = sorted(set(CARATTERISTICHE) - set(assegnazione))
        extra = sorted(set(assegnazione) - set(CARATTERISTICHE))

        if mancanti:
            errori.append(f"Caratteristiche mancanti: {', '.join(mancanti)}.")

        if extra:
            errori.append(f"Caratteristiche non valide: {', '.join(extra)}.")

    for caratteristica, valore in assegnazione.items():
        if caratteristica not in CARATTERISTICHE:
            continue

        try:
            valore = int(valore)
        except (TypeError, ValueError):
            errori.append(f"{caratteristica.capitalize()} deve essere un numero intero.")
            continue

        if valore < 3 or valore > 18:
            errori.append(
                f"{caratteristica.capitalize()} deve essere compresa tra 3 e 18."
            )

    if len(tiri) == 6:
        tiri_disponibili = list(tiri)

        for caratteristica in CARATTERISTICHE:
            valore = assegnazione.get(caratteristica)

            try:
                valore = int(valore)
            except (TypeError, ValueError):
                continue

            if valore in tiri_disponibili:
                tiri_disponibili.remove(valore)
            else:
                errori.append(
                    f"{caratteristica.capitalize()} non corrisponde a un tiro disponibile."
                )

        if tiri_disponibili:
            errori.append(
                f"Tiri non assegnati: {', '.join(str(v) for v in tiri_disponibili)}."
            )

    return not errori, errori


def applica_assegnazione(
    personaggio: dict[str, Any],
    tiri: list[int] | None,
    assegnazione: dict[str, int] | None,
) -> tuple[dict[str, Any], bool, list[str]]:
    """Applica l'assegnazione al personaggio solo se valida."""
    valida, errori = valida_assegnazione(tiri, assegnazione)

    if not valida:
        return dict(personaggio or {}), False, errori

    personaggio = dict(personaggio or {})

    for caratteristica in CARATTERISTICHE:
        personaggio[caratteristica] = int(assegnazione[caratteristica])

    personaggio["metodo_generazione"] = "becmi_flessibile_3d6"
    personaggio["tiri_caratteristiche"] = list(tiri or [])

    return personaggio, True, []


def crea_personaggio_becmi_flessibile(
    nome: str,
    classe: str,
    tiri: list[int] | None,
    assegnazione: dict[str, int] | None,
    **extra: Any,
) -> tuple[dict[str, Any] | None, list[str]]:
    """Crea una bozza di personaggio con caratteristiche BECMI flessibili."""
    personaggio: dict[str, Any] = {
        "nome": nome,
        "classe": classe,
        "livello": 1,
        "pf_attuali": 0,
        "pf_max": 0,
    }
    personaggio.update(extra)

    personaggio, valida, errori = applica_assegnazione(
        personaggio,
        tiri,
        assegnazione,
    )

    if not valida:
        return None, errori

    return personaggio, []
