"""Personaggi Ironsworn: statistiche, indicatori, slancio, impatti, asset e legacy."""

from __future__ import annotations

from typing import Iterator, Optional

from IRONSWORN import ironsworn_dadi as dadi
from IRONSWORN import ironsworn_dati as dati

ARRAY_STATISTICHE = (3, 2, 2, 1, 1)
NUM_ASSET_INIZIALI = 3
INDICATORI = ("health", "spirit", "supply")
NOMI_INDICATORI = {"health": "Salute", "spirit": "Spirito", "supply": "Provviste"}
NOMI_STAT = {"edge": "Scatto", "heart": "Cuore", "iron": "Ferro", "shadow": "Ombra", "wits": "Ingegno"}
INDICATORE_MAX = 5
INDICATORE_BLOCCATO_DA = {"health": "wounded", "spirit": "shaken", "supply": "unprepared"}
IMPATTI = ("wounded", "shaken", "unprepared", "encumbered", "maimed", "corrupted", "cursed", "tormented")
NOMI_IMPATTI = dict(zip(IMPATTI, ("Ferito", "Sconvolto", "Impreparato", "Sovraccarico", "Mutilato",
                                  "Corrotto", "Maledetto", "Tormentato")))
LEGACY = ("quests", "bonds", "discoveries")
ORIGINI = {"ironlander": "Abitante delle Terre del Ferro", "firstborn": "Primogenito (elfo)"}
XP_PER_ASSET_NUOVO, XP_PER_ABILITA = 3, 2


def crea_personaggio(
    nome: str, statistiche: dict[str, int], asset: list[str], origine: str = "ironlander"
) -> dict:
    """Crea un personaggio valido: array 3/2/2/1/1 e tre asset iniziali distinti."""
    nome = nome.strip()
    if origine not in ORIGINI:
        raise ValueError(f"Origine sconosciuta: {origine}. Usa {', '.join(ORIGINI)}.")
    if not nome or len(nome) > 60:
        raise ValueError("Il nome deve avere da 1 a 60 caratteri.")
    if set(statistiche) != set(dati.STATISTICHE):
        raise ValueError(f"Servono esattamente le statistiche: {', '.join(dati.STATISTICHE)}.")
    if sorted(statistiche.values(), reverse=True) != sorted(ARRAY_STATISTICHE, reverse=True):
        raise ValueError("Assegna i valori 3, 2, 2, 1, 1 alle cinque statistiche.")
    if len(asset) != NUM_ASSET_INIZIALI or len(set(asset)) != NUM_ASSET_INIZIALI:
        raise ValueError(f"Scegli {NUM_ASSET_INIZIALI} vantaggi distinti.")
    asset_pg = []
    for chiave in asset:
        a = dati.get_asset(chiave)
        abilita = [bool(ab.get("enabled")) for ab in a["abilities"]]
        if not abilita[0]:
            abilita[0] = True
        asset_pg.append({"id": chiave, "abilita": abilita})
    pg = {
        "nome": nome,
        "origine": origine,
        "statistiche": dict(statistiche),
        "indicatori": {m: INDICATORE_MAX for m in INDICATORI},
        "slancio": dadi.SLANCIO_INIZIALE,
        "impatti": {i: False for i in IMPATTI},
        "asset": asset_pg,
        "legacy": {k: 0 for k in LEGACY},
        "xp_guadagnata": 0,
        "xp_spesa": 0,
        "morto": False,
        "note": "",
    }
    return pg


def elenca_percorsi() -> dict[str, str]:
    """Asset selezionabili in creazione (in Ironsworn non esistono classi: gli asset ne fanno le veci)."""
    return {chiave: dati.nome_asset(chiave) for chiave in dati.elenca_asset()}


def numero_impatti(pg: dict) -> int:
    return sum(1 for attivo in pg["impatti"].values() if attivo)


def slancio_max(pg: dict) -> int:
    return dadi.SLANCIO_MAX - numero_impatti(pg)


def slancio_reset(pg: dict) -> int:
    return max(0, dadi.SLANCIO_INIZIALE - numero_impatti(pg))


def imposta_slancio(pg: dict, valore: int) -> int:
    pg["slancio"] = max(dadi.SLANCIO_MIN, min(slancio_max(pg), valore))
    return pg["slancio"]


def cambia_slancio(pg: dict, delta: int) -> int:
    return imposta_slancio(pg, pg["slancio"] + delta)


def brucia_slancio(pg: dict) -> int:
    """Restituisce lo slancio bruciato e lo riporta al valore di reset."""
    bruciato = pg["slancio"]
    pg["slancio"] = slancio_reset(pg)
    return bruciato


def condividi_provviste(party, valore=None):
    """Il primo membro vivo fa da riferimento quando le vecchie schede non concordano."""
    for pg in party:
        if pg.get("morto"):
            continue
        if valore is None:
            valore = pg["indicatori"]["supply"]
        pg["indicatori"]["supply"] = valore
        if pg["impatti"].get("unprepared") != (valore == 0):
            imposta_impatto(pg, "unprepared", valore == 0)


def cambia_indicatore(pg: dict, indicatore: str, delta: int) -> int:
    """Modifica un indicatore; il recupero è bloccato dall'impatto associato. Ritorna il valore."""
    if indicatore not in INDICATORI:
        raise ValueError(f"Indicatore sconosciuto: {indicatore}")
    if delta > 0 and pg["impatti"].get(INDICATORE_BLOCCATO_DA[indicatore]):
        return pg["indicatori"][indicatore]
    nuovo = pg["indicatori"][indicatore] + delta
    if indicatore == "supply" and nuovo <= 0 and delta < 0:
        imposta_impatto(pg, "unprepared")
        if nuovo < 0:
            pg["costo_provviste"] = pg.get("costo_provviste", 0) - nuovo
    pg["indicatori"][indicatore] = max(0, min(INDICATORE_MAX, nuovo))
    return pg["indicatori"][indicatore]


def imposta_impatto(pg: dict, impatto: str, attivo: bool = True) -> None:
    if impatto not in IMPATTI:
        raise ValueError(f"Debolezza sconosciuta: {impatto}")
    pg["impatti"][impatto] = attivo
    imposta_slancio(pg, pg["slancio"])


def guadagna_xp(pg: dict, quantita: int) -> None:
    pg["xp_guadagnata"] += max(0, quantita)


def xp_disponibile(pg: dict) -> int:
    return pg["xp_guadagnata"] - pg["xp_spesa"]


def acquista_asset(pg: dict, chiave: str) -> None:
    if any(a["id"] == chiave for a in pg["asset"]):
        raise ValueError("Possiedi già questo vantaggio.")
    if xp_disponibile(pg) < XP_PER_ASSET_NUOVO:
        raise ValueError("XP insufficiente.")
    a = dati.get_asset(chiave)
    pg["xp_spesa"] += XP_PER_ASSET_NUOVO
    pg["asset"].append({"id": chiave, "abilita": [bool(ab.get("enabled")) for ab in a["abilities"]]})


def abilita_abilita(pg: dict, chiave: str, indice: int) -> None:
    voce = next((a for a in pg["asset"] if a["id"] == chiave), None)
    if voce is None or not 0 <= indice < len(voce["abilita"]):
        raise ValueError("Vantaggio o abilità non validi.")
    if voce["abilita"][indice]:
        raise ValueError("Abilità già acquisita.")
    if xp_disponibile(pg) < XP_PER_ABILITA:
        raise ValueError("XP insufficiente.")
    pg["xp_spesa"] += XP_PER_ABILITA
    voce["abilita"][indice] = True


def _avanzamenti_vantaggi(pg: dict) -> Iterator[tuple[str, list[int]]]:
    catalogo = dati.elenca_asset()
    for posizione, vantaggio in enumerate(pg["asset"]):
        chiave = vantaggio["id"]
        iniziale = posizione < NUM_ASSET_INIZIALI
        # La creazione attiva sempre la prima abilità dei tre vantaggi iniziali.
        sbloccate = [
            indice
            for indice, (attiva, base) in enumerate(zip(vantaggio["abilita"], catalogo[chiave]["abilities"]))
            if attiva and not base.get("enabled") and not (iniziale and indice == 0)
        ]
        yield chiave, sbloccate


def nomi_vantaggi(pg: dict) -> list[str]:
    """Aggiunge un «+» per ogni abilità sbloccata con esperienza."""
    return [dati.nome_asset(chiave) + (" " + "+" * len(sbloccate) if sbloccate else "")
            for chiave, sbloccate in _avanzamenti_vantaggi(pg)]


def abilita_attiva(pg: dict, asset_id: str, indice: int) -> bool:
    return any(asset["id"] == asset_id and asset["abilita"][indice] for asset in pg["asset"])


def azione_vantaggio(pg: dict, vantaggio: dict) -> dict:
    if vantaggio["id"] == "combat_talent/fletcher" and vantaggio["abilita"][0]:
        return {"label": "Fabbrica frecce di qualità",
                "command": "/mossa procurati un vantaggio fabbrica-frecce ingegno"}
    if vantaggio["id"] == "combat_talent/archer" and vantaggio["abilita"][2]:
        azione = {"label": "Rifornisciti cacciando", "command": "/mossa rifornisciti cacciando"}
        if rifornimento_bloccato(pg):
            azione["blocco"] = BLOCCO_RIFORNIMENTO
        return azione
    return {}


BLOCCO_RIFORNIMENTO = "Provviste finite. Usa Soggiorna e scegli Equipaggiarsi prima di Rifornirti."


def rifornimento_bloccato(pg: dict) -> bool:
    return bool(pg["impatti"].get("unprepared") or not pg["indicatori"]["supply"])


def _mosse_con_arco(opzione: str) -> list[dict]:
    return [
        {"label": "Colpisci · Hai l’iniziativa", "command": f"/mossa colpisci {opzione}", "contesto": "personaggio"},
        {"label": "Scontrati · Il nemico ha l’iniziativa", "command": f"/mossa scontrati {opzione}", "contesto": "nemico"},
    ]


def comandi_combattimento(
    pg: dict, iniziativa: Optional[str] = None, *, raffica_usata: bool = False,
) -> list[dict]:
    gruppi = []
    if abilita_attiva(pg, "combat_talent/archer", 0) or any(
        nome.strip().casefold().partition(" ")[0] in {"arco", "bow", "longbow", "shortbow"}
        for nome in pg.get("inventario", [])
    ):
        gruppi.append({"label": "Attacco normale con l’arco", "options": _mosse_con_arco("arco")})
    if not raffica_usata and pg["indicatori"]["supply"] >= 1 and abilita_attiva(pg, "combat_talent/archer", 1):
        gruppi.append({"label": "Raffica di Arciere (1 Provvista)", "options": _mosse_con_arco("arciere")})
    if abilita_attiva(pg, "companion/cave_lion", 1):
        gruppi.append({
            "label": "Manda il felino all’attacco",
            "options": [
                {"label": "Entra nella Mischia · Inizia lo scontro", "command": "/mossa entra nella mischia felino",
                 "contesto": "fuori"},
                {"label": "Colpisci · Hai l’iniziativa", "command": "/mossa colpisci felino", "contesto": "personaggio"},
            ],
        })
    if iniziativa in (None, "fuori"):
        gruppi.insert(0, {"label": "Inizia lo scontro", "options": [
            {"label": "Entra nella Mischia", "command": "/mossa entra nella mischia", "contesto": "fuori"},
        ]})
    for gruppo in gruppi:
        gruppo["options"] = [opzione for opzione in gruppo["options"]
                             if iniziativa is None or opzione["contesto"] == iniziativa]
    return [gruppo for gruppo in gruppi if gruppo["options"]]


def testo_abilita_sbloccate(pg: dict) -> str:
    gruppi = []
    for chiave, sbloccate in _avanzamenti_vantaggi(pg):
        if sbloccate:
            abilita = "\n".join(f"• {dati.testo_abilita_asset(chiave, indice)}" for indice in sbloccate)
            gruppi.append(f"{dati.nome_asset(chiave)}\n{abilita}")
    return "Abilità sbloccate\n\n" + "\n\n".join(gruppi) if gruppi else ""


def riepilogo(pg: dict) -> str:
    st = " ".join(f"{NOMI_STAT[s]} {v}" for s, v in pg["statistiche"].items())
    ind = " ".join(f"{NOMI_INDICATORI[m]} {v}/{INDICATORE_MAX}" for m, v in pg["indicatori"].items())
    imp = ", ".join(NOMI_IMPATTI.get(i, i) for i, a in pg["impatti"].items() if a) or "nessuna"
    asset = ", ".join(nomi_vantaggi(pg))
    return (f"{pg['nome']} — {st}\n{ind} | Slancio {pg['slancio']} (max {slancio_max(pg)}, ripristino {slancio_reset(pg)})"
            f"\nDebolezze: {imp}\nVantaggi: {asset}\nXP {xp_disponibile(pg)} disponibili")
