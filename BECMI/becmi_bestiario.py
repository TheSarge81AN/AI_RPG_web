"""Bestiario BECMI basato sullo SRD 5.2.1 (GS, XP e budget di incontro).

Separato dal bestiario Ironsworn: non importa nulla degli altri motori.
Dati: dati/bestiario_srd521.json, generato da tools/estrai_bestiario_srd.py.
Contenuto SRD 5.2.1 (c) Wizards of the Coast LLC, licenza CC BY 4.0.
"""

from __future__ import annotations

import json
import os
import random
from functools import lru_cache
from typing import Iterable, Optional

PERCORSO_DATI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dati", "bestiario_srd521.json")
LIVELLO_MASSIMO_SRD = 20
CREATURE_PER_PERSONAGGIO = 2

# XP Budget per Character (SRD 5.2.1, "Building Combat Encounters"): livello -> (basso, moderato, alto)
BUDGET_XP = {
    1: (50, 75, 100), 2: (100, 150, 200), 3: (150, 225, 400), 4: (250, 375, 500),
    5: (500, 750, 1100), 6: (600, 1000, 1400), 7: (750, 1300, 1700), 8: (1000, 1700, 2100),
    9: (1300, 2000, 2600), 10: (1600, 2300, 3100), 11: (1900, 2900, 4100), 12: (2200, 3700, 4700),
    13: (2600, 4200, 5400), 14: (2900, 4900, 6200), 15: (3300, 5400, 7800), 16: (3800, 6100, 9800),
    17: (4500, 7200, 11700), 18: (5000, 8700, 14200), 19: (5500, 10700, 17200), 20: (6400, 13200, 22000),
}
DIFFICOLTA = {"low": 0, "moderate": 1, "high": 2}
ALIAS_DIFFICOLTA = {"bassa": "low", "media": "moderate", "moderata": "moderate", "alta": "high"}
NOME_DIFFICOLTA = {"low": "bassa", "moderate": "moderata", "high": "alta"}


def normalizza_difficolta(difficolta: str) -> str:
    chiave = str(difficolta).strip().lower()
    chiave = ALIAS_DIFFICOLTA.get(chiave, chiave)
    if chiave not in DIFFICOLTA:
        raise ValueError(f"Difficolta sconosciuta: {difficolta}. Usa low, moderate o high.")
    return chiave


def livello_srd(livello: int) -> int:
    """Livello BECMI (1-36) ricondotto alla tabella SRD (1-20): oltre il 20 si usa il 20."""
    return max(1, min(LIVELLO_MASSIMO_SRD, int(livello)))


def livello_medio(livelli: Iterable[int]) -> int:
    valori = [int(v) for v in livelli]
    if not valori:
        return 1
    return int(sum(valori) / len(valori) + 0.5)


def budget_xp(livello: int, n_pg: int, difficolta: str = "moderate") -> int:
    voce = BUDGET_XP[livello_srd(livello)][DIFFICOLTA[normalizza_difficolta(difficolta)]]
    return voce * max(1, int(n_pg))


def max_creature(n_pg: int) -> int:
    return CREATURE_PER_PERSONAGGIO * max(1, int(n_pg))


@lru_cache(maxsize=None)
def _carica(percorso: str) -> tuple:
    if not os.path.isfile(percorso):
        raise FileNotFoundError(f"Bestiario SRD non trovato: {percorso}")
    with open(percorso, encoding="utf-8") as f:
        dati = json.load(f)
    mostri = []
    for voce in dati["mostri"]:
        mostro = dict(voce)
        mostro["sciame"] = mostro["tipo"].startswith("Swarm of")
        if mostro["sciame"]:
            ultima = mostro["tipo"].split()[-1]
            mostro["tipo"] = ultima[:-1] if ultima.endswith("s") else ultima
        mostri.append(mostro)
    return tuple(mostri)


def carica_bestiario(percorso: Optional[str] = None) -> list[dict]:
    return [dict(m) for m in _carica(percorso or PERCORSO_DATI)]


def elenca_mostri(tipi: Optional[Iterable[str]] = None, gs_max: Optional[float] = None,
                  percorso: Optional[str] = None) -> list[dict]:
    tipi_cf = {t.casefold() for t in tipi} if tipi else None
    return [
        m for m in carica_bestiario(percorso)
        if (tipi_cf is None or m["tipo"].casefold() in tipi_cf)
        and (gs_max is None or m["gs_valore"] <= gs_max)
    ]


def _candidati(budget: int, n_pg: int, tipi, percorso) -> list[dict]:
    minimo = budget / max_creature(n_pg)
    return [m for m in elenca_mostri(tipi, percorso=percorso) if 0 < m["xp"] <= budget and m["xp"] >= minimo]


def scegli_incontro(livello: int, n_pg: int, difficolta: str = "moderate",
                    tipi: Optional[Iterable[str]] = None, rng: Optional[random.Random] = None,
                    percorso: Optional[str] = None) -> dict:
    """Sceglie un incontro entro il budget XP, con al massimo due creature per personaggio."""
    generatore = rng or random
    budget = budget_xp(livello, n_pg, difficolta)
    limite = max_creature(n_pg)
    principali = _candidati(budget, n_pg, tipi, percorso)
    if not principali:
        raise ValueError("Nessuna creatura adatta al budget indicato.")
    principale = generatore.choice(principali)
    quantita = min(budget // principale["xp"], limite)
    gruppi = [{"nome": principale["nome"], "gs": principale["gs"], "xp": principale["xp"], "quantita": quantita}]
    speso = principale["xp"] * quantita
    avanzo, posti = budget - speso, limite - quantita
    if posti > 0:
        secondari = [m for m in elenca_mostri(tipi, percorso=percorso)
                     if 0 < m["xp"] <= avanzo and m["nome"] != principale["nome"]]
        if secondari:
            secondario = generatore.choice(secondari)
            q2 = min(avanzo // secondario["xp"], posti)
            gruppi.append({"nome": secondario["nome"], "gs": secondario["gs"],
                           "xp": secondario["xp"], "quantita": q2})
            speso += secondario["xp"] * q2
    return {"budget": budget, "xp_totale": speso, "creature": sum(g["quantita"] for g in gruppi), "gruppi": gruppi}


def descrivi_incontro(incontro: dict) -> str:
    parti = ", ".join(f"{g['quantita']} x {g['nome']} (GS {g['gs']}, {g['xp']} XP)" for g in incontro["gruppi"])
    return f"{parti} - totale {incontro['xp_totale']} XP su un budget di {incontro['budget']}"


def esempi_creature(budget: int, n_pg: int, quanti: int = 12, percorso: Optional[str] = None) -> list[dict]:
    """Creature nel budget, distribuite in modo uniforme per XP (ordine deterministico)."""
    candidati = sorted(_candidati(budget, n_pg, None, percorso), key=lambda m: (m["xp"], m["nome"]))
    if len(candidati) <= quanti:
        return candidati
    passo = (len(candidati) - 1) / (quanti - 1)
    return [candidati[round(i * passo)] for i in range(quanti)]


def blocco_prompt(livelli_party: Iterable[int], difficolta: str = "moderate",
                  percorso: Optional[str] = None) -> str:
    livelli = [int(v) for v in livelli_party]
    n_pg = max(1, len(livelli))
    livello = livello_medio(livelli)
    difficolta = normalizza_difficolta(difficolta)
    budget = budget_xp(livello, n_pg, difficolta)
    esempi = esempi_creature(budget, n_pg, percorso=percorso)
    if not esempi:
        return ""
    elenco = "; ".join(f"{m['nome']} (GS {m['gs']}, {m['xp']} XP)" for m in esempi)
    return (
        f"\nBESTIARIO BECMI (SRD 5.2.1): il party ha {n_pg} PG di livello medio {livello}. Per incontri NON previsti "
        "dal modulo (incontri erranti, imboscate, rinforzi, sviluppi di trama) non riutilizzare i mostri del "
        "modulo: scegli creature coerenti con ambiente e storia dal bestiario dello SRD. Budget massimo "
        f"{budget} XP (difficolta {NOME_DIFFICOLTA[difficolta]}): la somma degli XP delle creature non deve superarlo, "
        f"con al massimo {max_creature(n_pg)} creature in totale. Esempi entro il budget: {elenco}. "
        "Indica sempre nome, GS e numero delle creature scelte.\n"
    )
