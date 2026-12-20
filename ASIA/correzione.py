"""Rettifiche esplicite del creatore, senza generazione IA né tiri."""
import hashlib
import json
import re

import memoria_narrativa as memoria
from IRONSWORN.ironsworn_tracce import TACCHE_TRACCIA
from .regista import KEY as REGIA

INDICATORI = {"health": "Salute", "spirit": "Spirito", "slancio": "Slancio"}
SCENA = {"luogo": "Posizione", "situazione": "Situazione", "presenti": "PNG presenti"}
RICHIESTA = re.compile(
    r"\b(?:modifica|correggi|rettifica|aggiorna|imposta|sistema|allinea|comunica al regista)\b"
    r".{0,80}?\b(?:memoria|posizione|luogo|scena|presenti|salute|spirito|slancio)\b", re.I | re.S)


def verifica_stato(avventura):
    sessione = avventura["stato_dungeon"]["ironsworn"]
    if sessione.get("narrazione_in_sospeso"):
        raise ValueError("Prima completa la narrazione con /riprendi.")
    if sessione.get("costo_pericolo_in_sospeso") or sessione.get("tiro_in_sospeso"):
        raise ValueError("Prima completa il tiro o la scelta in sospeso.")


def versione(avventura, pg):
    stato = avventura["stato_dungeon"]
    dati = [avventura["id"], len(avventura["storia"]), avventura["storia"][-1:],
            stato.get(memoria.KEY), pg]
    return hashlib.sha256(json.dumps(dati, sort_keys=True).encode()).hexdigest()


def valori(avventura, pg):
    mondo = avventura["stato_dungeon"].get(memoria.KEY, {}).get("mondo", {})
    return {"luogo": mondo.get("luogo", ""), "situazione": mondo.get("situazione", ""),
            "presenti": ", ".join(mondo.get("presenti", [])),
            "health": pg["indicatori"]["health"], "spirit": pg["indicatori"]["spirit"],
            "slancio": pg["slancio"]}


def proposta(avventura, pg, testo):
    verifica_stato(avventura)
    prima = valori(avventura, pg)
    dopo = prima.copy()
    viaggi = [t["nome"] for t in avventura["stato_dungeon"]["ironsworn"]["tracce"]
              if t["tipo"] == "viaggio" and not t.get("completata")]
    posizione = re.search(r"\b(?:posizione|luogo)\s*[:=]\s*([^,;.\n]+)", testo, re.I)
    meta = re.search(r"\bin viaggio (?:verso|per) (.+?)(?:[,.;!\n]|$)", testo, re.I)
    if posizione:
        dopo["luogo"] = posizione[1].strip()
    elif meta or re.search(r"\b(?:posizione|luogo)\b", testo, re.I):
        nome = meta[1].strip() if meta else next((v for v in viaggi if memoria.mentioned(v, testo)), "")
        if not nome:
            attivi = [t["nome"] for t in avventura["stato_dungeon"]["ironsworn"]["tracce"]
                      if t["tipo"] == "viaggio" and not t.get("completata") and t["tacche"] < TACCHE_TRACCIA]
            if len(attivi) == 1:
                nome = attivi[0]
        if nome:
            dopo.update(luogo=f"In viaggio verso {nome}", situazione="In viaggio")
    for campo, etichetta in INDICATORI.items():
        # Solo valori finali espliciti. Una perdita narrata potrebbe essere già stata applicata.
        valore = re.search(rf"\b{etichetta}\s*(?:a|è|:|=)\s*(-?\d{{1,2}})\b", testo, re.I)
        if valore:
            dopo[campo] = int(valore[1])
    if dopo["luogo"] != prima["luogo"]:
        dopo["presenti"] = ""
    return {"actor": pg["nome"], "baseline": versione(avventura, pg), "current": prima, "values": dopo}


def applica(avventura, pg, modifiche):
    verifica_stato(avventura)
    if not isinstance(modifiche, dict) or not modifiche or modifiche.keys() - (SCENA | INDICATORI).keys():
        raise ValueError("Seleziona almeno una modifica valida.")
    prima = valori(avventura, pg)
    if modifiche.get("luogo", prima["luogo"]) != prima["luogo"] and prima["presenti"] and "presenti" not in modifiche:
        raise ValueError("Verifica i PNG presenti nel nuovo luogo.")
    modifiche = {k: v for k, v in modifiche.items()
                 if v != prima[k] or (k == "presenti" and modifiche.get("luogo", prima["luogo"]) != prima["luogo"])}
    if not modifiche:
        raise ValueError("I valori sono già aggiornati.")
    stato = avventura["stato_dungeon"]
    mondo = {}
    for campo in SCENA.keys() & modifiche.keys():
        valore = modifiche[campo]
        if campo == "presenti" and valore == "":
            mondo[campo] = []
        elif not memoria.valid(valore, 360) or valore.strip().startswith("/"):
            raise ValueError(f"{SCENA[campo]} non valido.")
        elif campo == "presenti":
            nomi = list(dict.fromkeys(n.strip() for n in valore.split(",")))
            if len(nomi) > 30 or not all(memoria.valid(n, 80) for n in nomi):
                raise ValueError("Separa i nomi dei PNG con una virgola.")
            mondo[campo] = nomi
        else:
            mondo[campo] = valore.strip()
    if mondo:
        if "luogo" in mondo:
            mondo.setdefault("presenti", [])
        patch = {"mondo": mondo, "transizione": "Rettifica confermata dal creatore"}
        schede = stato.get(memoria.KEY, {}).get("png", {})
        if "luogo" in mondo:
            patch["png"] = {nome: {"luogo": mondo["luogo"]} for nome in mondo["presenti"]
                            if memoria.canonical(schede, nome) in schede}
        memoria.extract(avventura, "Rettifica.\n[MEMORIA] " + json.dumps(patch, ensure_ascii=False))
        stato["ironsworn"].pop("viaggio_previsto", None)
    stato.pop(REGIA, None)
    return {k: v for k, v in modifiche.items() if k in INDICATORI}
