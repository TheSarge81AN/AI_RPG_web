"""Contratto web per la creazione flessibile BECMI.

Il modulo espone funzioni pronte per essere collegate a `dnd_web.py` senza
modificare direttamente il file finché non sarà disponibile la versione
integrale. Usa `character_creation` e `character_state`.
"""

from __future__ import annotations

from typing import Any

import character_creation
import character_state


def genera_tiri_becmi_web() -> dict[str, Any]:
    """Restituisce i sei tiri 3d6 per la creazione flessibile."""
    tiri = character_creation.genera_tiri_becmi()
    return {
        "metodo": "becmi_flessibile_3d6",
        "tiri": tiri,
        "caratteristiche": list(character_creation.CARATTERISTICHE),
    }


def valida_assegnazione_web(payload: dict[str, Any] | None) -> dict[str, Any]:
    """Valida il payload di assegnazione dei tiri alle caratteristiche."""
    payload = payload or {}
    tiri = payload.get("tiri") or []
    assegnazione = payload.get("assegnazione") or {}

    valida, errori = character_creation.valida_assegnazione(tiri, assegnazione)

    return {
        "valida": valida,
        "errori": errori,
        "tiri": list(tiri),
        "assegnazione": dict(assegnazione),
    }


def crea_personaggio_web(payload: dict[str, Any] | None) -> dict[str, Any]:
    """Crea un personaggio BECMI flessibile a partire dal payload web."""
    payload = payload or {}
    nome = payload.get("nome")
    classe = payload.get("classe")
    tiri = payload.get("tiri") or []
    assegnazione = payload.get("assegnazione") or {}

    personaggio, errori = character_creation.crea_personaggio_becmi_flessibile(
        nome,
        classe,
        tiri,
        assegnazione,
    )

    if personaggio is None:
        return {
            "creato": False,
            "errori": errori,
            "personaggio": None,
        }

    valida, errori_stato = character_state.valida_personaggio(personaggio)

    if not valida:
        return {
            "creato": False,
            "errori": errori_stato,
            "personaggio": None,
        }

    stato = character_state.stato_personaggio(personaggio)
    for caratteristica in character_state.CARATTERISTICHE:
        stato[caratteristica] = int(personaggio.get(caratteristica, 0))

    return {
        "creato": True,
        "errori": [],
        "personaggio": stato,
    }
