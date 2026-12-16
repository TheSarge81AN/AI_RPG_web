"""Bestiario Ironsworn: nemici del Datasworn "classic", separato dal bestiario BECMI."""

from __future__ import annotations

import random
from typing import Optional, Union

from IRONSWORN import ironsworn_dati as dati
from IRONSWORN import ironsworn_tracce as tracce

RANGHI_NUMERO = {"troublesome": 1, "dangerous": 2, "formidable": 3, "extreme": 4, "epic": 5}
NUMERO_RANGHI = {numero: chiave for chiave, numero in RANGHI_NUMERO.items()}
TIPI_MINACCIA = ("voto", "combattimento")
RANGO_PREDEFINITO = "troublesome"
NATURE = {"Ironlander": "Abitante delle Terre del Ferro", "Firstborn": "Primogenito",
          "Animal": "Animale", "Beast": "Bestia", "Horror": "Orrore"}
NOMI = {
    "Broken": "Spezzato", "Common Folk": "Gente comune", "Hunter": "Cacciatore",
    "Mystic": "Mistico", "Raider": "Predone", "Warrior": "Guerriero", "Elf": "Elfo",
    "Giant": "Gigante", "Primordial": "Primordiale", "Troll": "Troll", "Varou": "Varou",
    "Bear": "Orso", "Boar": "Cinghiale", "Gaunt": "Emaciato", "Marsh Rat": "Ratto di palude",
    "Wolf": "Lupo", "Basilisk": "Basilisco", "Elder Beast": "Bestia ancestrale",
    "Harrow Spider": "Ragno del tormento", "Leviathan": "Leviatano", "Mammoth": "Mammut",
    "Wyvern": "Viverna", "Bonewalker": "Scheletro errante", "Frostbound": "Vincolato al gelo",
    "Chimera": "Chimera", "Haunt": "Spettro", "Hollow": "Svuotato", "Iron Revenant": "Redivivo di ferro",
    "Sodden": "Annegato",
}


def _numero_rango(rango: Union[int, str]) -> int:
    if isinstance(rango, int):
        if rango not in NUMERO_RANGHI:
            raise ValueError(f"Rango sconosciuto: {rango}. Usa un numero da 1 a 5.")
        return rango
    return RANGHI_NUMERO[tracce.normalizza_rango(rango)]


def elenca_nemici(rango: Union[int, str, None] = None, natura: Optional[str] = None) -> list[dict]:
    """Nemici (npcs) del Datasworn, filtrabili per rango e natura, ordinati per id."""
    numero = _numero_rango(rango) if rango is not None else None
    natura_cf = natura.strip().casefold() if natura else None
    nemici = []
    for gruppo_chiave, gruppo in dati.elenca_voci("npcs").items():
        for npc in (gruppo.get("contents") or {}).values():
            if not isinstance(npc, dict) or npc.get("rank") not in NUMERO_RANGHI:
                continue
            if numero is not None and npc["rank"] != numero:
                continue
            if natura_cf and str(npc.get("nature", "")).casefold() != natura_cf:
                continue
            nemici.append({
                "id": npc.get("_id", ""),
                "nome": npc.get("name", ""),
                "gruppo": gruppo_chiave,
                "rango": npc["rank"],
                "rango_chiave": NUMERO_RANGHI[npc["rank"]],
                "natura": npc.get("nature", ""),
                "caratteristiche": list(npc.get("features") or []),
                "motivazioni": list(npc.get("drives") or []),
                "tattiche": list(npc.get("tactics") or []),
            })
    return sorted(nemici, key=lambda n: n["id"])


def scegli_nemico(rango: Union[int, str], natura: Optional[str] = None,
                  rng: Optional[random.Random] = None) -> dict:
    candidati = elenca_nemici(rango=rango, natura=natura)
    if not candidati:
        raise ValueError(f"Nessun nemico di rango {rango} e natura {natura or 'qualsiasi'}.")
    return (rng or random).choice(candidati)


def rango_minaccia(lista_tracce: list[dict]) -> str:
    """Rango piu alto tra voti e combattimenti ancora aperti; predefinito: problematico."""
    ranghi = [
        RANGHI_NUMERO[t["rango"]] for t in lista_tracce
        if t.get("tipo") in TIPI_MINACCIA and not t.get("completata") and t.get("rango") in RANGHI_NUMERO
    ]
    return NUMERO_RANGHI[max(ranghi)] if ranghi else RANGO_PREDEFINITO


def blocco_prompt(lista_tracce: list[dict]) -> str:
    """Elenco di nemici adatti alla minaccia attuale (rango corrente e uno sotto)."""
    rango = rango_minaccia(lista_tracce)
    numero = RANGHI_NUMERO[rango]
    candidati = elenca_nemici(rango=numero)
    if numero > 1:
        candidati += elenca_nemici(rango=numero - 1)
    if not candidati:
        return ""
    righe = [f"- {NOMI[n['nome']]} ({tracce.RANGHI[n['rango_chiave']][0]}, {NATURE[n['natura']]})" for n in candidati]
    return (
        "\nBESTIARIO IRONSWORN: per nemici non previsti dal modulo (incontri imprevisti, imboscate, rinforzi) "
        "non riutilizzare i nemici del modulo: scegli solo dall'elenco seguente, adatto al rango della minaccia "
        f"attuale ({tracce.RANGHI[rango][0]}). Se nessuno e adatto, narra la minaccia senza inventare un nemico "
        "con statistiche. Indica sempre nome e rango del nemico scelto.\n" + "\n".join(righe) + "\n"
    )
