"""Generazione e validazione dei tiri BECMI per l'interfaccia web."""

from __future__ import annotations

import hmac
import secrets
from typing import Any

import character_creation
import character_state


METODO_FLESSIBILE = "becmi_flessibile_3d6"
_CHIAVE_TIRI = secrets.token_bytes(32)


def _firma_tiri(tiri: list[int], sessione: str) -> str:
    return hmac.digest(_CHIAVE_TIRI, sessione.encode("utf-8") + b"\0" + bytes(tiri), "sha256").hex()


def genera_tiri_becmi_web(sessione: str = "") -> dict[str, Any]:
    """Restituisce i sei tiri 3d6 per la creazione flessibile."""
    tiri = character_creation.genera_tiri_becmi()
    risultato = {
        "metodo": METODO_FLESSIBILE,
        "tiri": tiri,
        "caratteristiche": list(character_creation.CARATTERISTICHE),
    }
    if sessione:
        risultato["firma"] = _firma_tiri(tiri, sessione)
    return risultato


def applica_tiri_becmi_web(personaggio: dict, payload: dict, sessione: str) -> dict:
    """Applica solo tiri emessi dal server per la sessione corrente."""
    tiri = payload.get("tiri")
    firma = payload.get("firma")
    if (
        not isinstance(tiri, list)
        or len(tiri) != len(character_creation.CARATTERISTICHE)
        or any(type(tiro) is not int or not 3 <= tiro <= 18 for tiro in tiri)
        or not isinstance(firma, str)
        or not firma.isascii()
        or not hmac.compare_digest(_firma_tiri(tiri, sessione), firma)
    ):
        raise ValueError("Tiri non validi per questa sessione. Riapri la creazione e tira di nuovo.")

    assegnazione = payload.get("assegnazione")
    if not isinstance(assegnazione, dict) or any(type(valore) is not int for valore in assegnazione.values()):
        raise ValueError("Assegna un tiro a ciascuna caratteristica.")
    personaggio, valida, errori = character_creation.applica_assegnazione(personaggio, tiri, assegnazione)
    if not valida:
        raise ValueError(" ".join(errori))
    return personaggio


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
