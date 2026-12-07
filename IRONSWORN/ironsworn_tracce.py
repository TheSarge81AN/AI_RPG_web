"""Tracce di progresso Ironsworn: voti, viaggi, combattimenti e legami."""

from __future__ import annotations

import uuid
from typing import Optional

TACCHE_TRACCIA = 40

# rango: (nome, tacche per segno)
RANGHI = {
    "troublesome": ("Preoccupante", 12),
    "dangerous": ("Pericoloso", 8),
    "formidable": ("Spaventoso", 4),
    "extreme": ("Estremo", 2),
    "epic": ("Epico", 1),
}
ALIAS_RANGHI = {
    **{nome.casefold(): chiave for chiave, (nome, _) in RANGHI.items()},
    "problematico": "troublesome", "formidabile": "formidable",
}
TIPI = ("voto", "viaggio", "combattimento", "legame", "altro")


def normalizza_tipo(tipo: str) -> str:
    return "voto" if tipo == "giuramento" else tipo


def nome_tipo(tipo: str) -> str:
    return "giuramento" if tipo == "voto" else tipo


def normalizza_rango(rango: str) -> str:
    chiave = str(rango).strip().lower()
    chiave = ALIAS_RANGHI.get(chiave, chiave)
    if chiave not in RANGHI:
        raise ValueError(f"Grado sconosciuto: {rango}. Usa {', '.join(nome for nome, _ in RANGHI.values())}")
    return chiave


def nuova_traccia(tipo: str, nome: str, rango: str, proprietario: str = "") -> dict:
    tipo = normalizza_tipo(tipo)
    if tipo not in TIPI:
        raise ValueError(f"Tipo di traccia sconosciuto: {tipo}")
    return {
        "id": uuid.uuid4().hex[:8], "tipo": tipo, "nome": nome.strip() or tipo,
        "rango": normalizza_rango(rango), "tacche": 0, "proprietario": proprietario,
        "completata": False,
    }


def segna_progresso(traccia: dict, volte: int = 1) -> int:
    """Aggiunge `volte` segni di progresso; restituisce le tacche effettivamente aggiunte."""
    if volte < 1:
        raise ValueError("Il numero di segni deve essere positivo.")
    prima = traccia["tacche"]
    traccia["tacche"] = min(TACCHE_TRACCIA, prima + RANGHI[traccia["rango"]][1] * volte)
    return traccia["tacche"] - prima


def segna_tacche(traccia: dict, tacche: int) -> None:
    traccia["tacche"] = max(0, min(TACCHE_TRACCIA, traccia["tacche"] + tacche))


def caselle_piene(traccia: dict) -> int:
    return traccia["tacche"] // 4


def trova_traccia(tracce: list[dict], riferimento: str) -> Optional[dict]:
    """Trova una traccia per id o per prefisso del nome (senza distinzione di maiuscole)."""
    rif = riferimento.strip().lower()
    for t in tracce:
        if t["id"] == rif:
            return t
    trovate = [t for t in tracce if t["nome"].lower().startswith(rif)]
    return trovate[0] if len(trovate) == 1 else None


def descrivi(traccia: dict, *, mostra_id: bool = True) -> str:
    stato = " [completata]" if traccia.get("completata") else ""
    prefisso = f"{traccia['id']} · " if mostra_id else ""
    return (f"{prefisso}{nome_tipo(traccia['tipo'])} · {traccia['nome']} "
            f"({RANGHI[traccia['rango']][0]}) {caselle_piene(traccia)}/10{stato}")
