"""Accesso ai dati Datasworn (ruleset Ironsworn "classic") con cache e indici."""

from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from typing import Any, Optional
from IRONSWORN.ironsworn_asset_it import ABILITA_ASSET, NOMI_ASSET
from IRONSWORN.ironsworn_mosse_it import ALIAS_MOSSE, NOMI_MOSSE

DATASWORN_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vendor", "datasworn", "datasworn")
DATASWORN_REPO = "https://github.com/rsek/datasworn"
DATASWORN_RULESETS = ("classic", "delve", "starforged")
CATEGORIE_ASSET = ("path", "combat_talent", "companion", "ritual")
STATISTICHE = ("edge", "heart", "iron", "shadow", "wits")

_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")


def pulisci_testo(testo: str) -> str:
    """Rimuove link e grassetti markdown dei testi Datasworn."""
    return _LINK.sub(r"\1", testo).replace("__", "").replace("**", "")


@lru_cache(maxsize=None)
def carica_datasworn(ruleset: str = "classic") -> dict:
    """Carica un ruleset JSON dal repository Datasworn (submodule in vendor/datasworn)."""
    if ruleset not in DATASWORN_RULESETS:
        raise ValueError(f"Ruleset Datasworn sconosciuto: {ruleset}")
    percorso = os.path.join(DATASWORN_DIR, ruleset, f"{ruleset}.json")
    if not os.path.isfile(percorso):
        raise FileNotFoundError(
            f"Datasworn non trovato: esegui 'git submodule update --init' per scaricare {DATASWORN_REPO}"
        )
    with open(percorso, encoding="utf-8") as f:
        return json.load(f)


def regole() -> dict:
    return carica_datasworn()["rules"]


def elenca_asset(categoria: Optional[str] = None) -> dict[str, dict]:
    """Asset indicizzati come 'categoria/chiave'."""
    risultato = {}
    for cat, gruppo in carica_datasworn()["assets"].items():
        if categoria and cat != categoria:
            continue
        for chiave, asset in gruppo["contents"].items():
            risultato[f"{cat}/{chiave}"] = asset
    return risultato


def get_asset(chiave: str) -> dict:
    asset = elenca_asset().get(chiave)
    if asset is None:
        raise KeyError(f"Asset sconosciuto: {chiave}")
    return asset


def nome_asset(chiave: str) -> str:
    return NOMI_ASSET[chiave.split("/")[-1]]


def testo_abilita_asset(chiave: str, indice: int) -> str:
    return ABILITA_ASSET[chiave.split("/")[-1]][indice]


def nome_mossa(chiave: str) -> str:
    return NOMI_MOSSE[chiave.split("/")[-1]]


def elenca_mosse() -> dict[str, dict]:
    """Mosse indicizzate come 'categoria/chiave' (es. 'adventure/face_danger')."""
    risultato = {}
    for cat, gruppo in carica_datasworn()["moves"].items():
        for chiave, mossa in gruppo["contents"].items():
            risultato[f"{cat}/{chiave}"] = mossa
    return risultato


def trova_mossa(nome: str) -> tuple[str, dict]:
    """Trova una mossa per chiave completa, chiave breve o nome (anche con spazi)."""
    testo = nome.strip().casefold().replace("’", "'")
    cerca = ALIAS_MOSSE.get(testo, testo.replace(" ", "_").replace("-", "_"))
    mosse = elenca_mosse()
    if cerca in mosse:
        return cerca, mosse[cerca]
    for chiave, mossa in mosse.items():
        if chiave.split("/")[1] == cerca or nome_mossa(chiave).casefold().replace("’", "'") == testo:
            return chiave, mossa
    candidate = [(c, m) for c, m in mosse.items() if c.split("/")[1].startswith(cerca)]
    if len(candidate) == 1:
        return candidate[0]
    raise KeyError(f"Mossa sconosciuta: {nome}")


def opzioni_tiro(mossa: dict) -> list[dict]:
    """Opzioni di tiro (statistica, indicatore o traccia) previste dalla mossa."""
    opzioni = []
    for cond in (mossa.get("trigger") or {}).get("conditions") or []:
        for opz in cond.get("roll_options") or []:
            if opz not in opzioni:
                opzioni.append(opz)
    return opzioni


def elenca_oracoli() -> dict[str, dict]:
    """Oracoli rollable indicizzati come 'gruppo/chiave' (es. 'action_and_theme/action')."""
    risultato: dict[str, dict] = {}

    def visita(nodo: dict, prefisso: str):
        for chiave, valore in nodo.items():
            if not isinstance(valore, dict):
                continue
            if str(valore.get("type", "")).startswith("oracle_rollable"):
                risultato[prefisso + chiave] = valore
            elif "contents" in valore:
                visita(valore["contents"], prefisso + chiave + "/")

    visita(carica_datasworn()["oracles"], "")
    return risultato


def elenca_voci(sezione: str) -> dict[str, dict]:
    """Voci di npcs/atlas e simili: restituisce le collezioni di primo livello per chiave."""
    return carica_datasworn().get(sezione, {})
