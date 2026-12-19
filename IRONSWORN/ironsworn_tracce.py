"""Tracce di progresso Ironsworn: voti, viaggi, combattimenti e legami."""

from __future__ import annotations

import random
import re
import shlex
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
# d100 → rango del viaggio (soglia massima inclusa). Regola di progetto: il rango si tira una volta per viaggio.
RANGO_VIAGGIO = ((30, "troublesome"), (65, "dangerous"), (90, "formidable"), (98, "extreme"), (100, "epic"))
TIPI = ("voto", "viaggio", "combattimento", "legame", "altro")
MOSSE_CHIUSURA = {
    "voto": "quest/fulfill_your_vow",
    "viaggio": "adventure/reach_your_destination",
    "combattimento": "combat/end_the_fight",
}


def tira_rango_viaggio(rng=None) -> tuple[int, str]:
    """Tira il d100 del rango; con i dadi manuali chiede il valore al giocatore."""
    tiro = (rng or random).randint(1, 100)
    return tiro, next(rango for soglia, rango in RANGO_VIAGGIO if tiro <= soglia)


def normalizza_tipo(tipo: str) -> str:
    return "voto" if tipo == "giuramento" else tipo


def nome_tipo(tipo: str) -> str:
    return "giuramento" if tipo == "voto" else tipo


def normalizza_nome(nome: str) -> str:
    titolo, separatore, ripetizione = nome.strip().partition(" /segna ")
    if not separatore or ripetizione.strip().casefold() != titolo.casefold():
        titolo = nome.strip()
    if len(titolo) >= 2 and titolo[0] == titolo[-1] == '"':
        titolo = titolo[1:-1].strip()
    return titolo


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
        "id": uuid.uuid4().hex[:8], "tipo": tipo, "nome": normalizza_nome(nome) or tipo,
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


def descrivi_azione(azione: str, tracce: list[dict]) -> str:
    """Converte un comando sulle tracce in una dichiarazione per la cronaca."""
    comando = azione.split(maxsplit=1)[0].casefold() if azione.strip() else ""
    if comando not in ("/esitogiuramento", "/esitovoto", "/completa", "/segna"):
        return azione
    try:
        parti = shlex.split(azione)
    except ValueError:
        return azione
    if len(parti) < 2:
        return azione
    traccia = trova_traccia(tracce, parti[1])
    nome = normalizza_nome(traccia["nome"]) if traccia else ""
    if not nome and not re.fullmatch(r"[a-fA-F0-9]{8}", parti[1]):
        nome = normalizza_nome(parti[1])
    etichetta = f" «{nome}»" if nome else ""
    if comando in ("/esitogiuramento", "/esitovoto") and len(parti) >= 3:
        if parti[2] == "rinuncia":
            return f"Rinuncio al giuramento{etichetta}."
        if parti[2] == "rinnova":
            return f"Rinnovo il giuramento{etichetta}."
        return azione
    if comando == "/segna":
        return f"Segno progresso sulla traccia{etichetta}."
    tipo = traccia["tipo"] if traccia else ""
    if tipo == "voto":
        return f"Tiro per adempiere al giuramento{etichetta}."
    if tipo == "viaggio":
        return f"Tiro per raggiungere la destinazione{etichetta}."
    if tipo == "combattimento":
        return f"Tiro per porre fine allo scontro{etichetta}."
    return f"Tiro per completare la traccia{etichetta}."


def descrivi(traccia: dict, *, mostra_id: bool = True) -> str:
    stato = " [completata]" if traccia.get("completata") else ""
    prefisso = f"{traccia['id']} · " if mostra_id else ""
    return (f"{prefisso}{nome_tipo(traccia['tipo'])} · {traccia['nome']} "
            f"({RANGHI[traccia['rango']][0]}) {caselle_piene(traccia)}/10{stato}")
