"""Indicazioni al Narratore e scelte facoltative sulle tracce Ironsworn."""
import json

from IRONSWORN import ironsworn_dadi as dadi, ironsworn_sessione as sessione, ironsworn_tracce as tracce

AZIONI = {
    "viaggio": ("Raggiungi la destinazione", "Prosegui il viaggio",
                "Proseguo il viaggio esplorando il percorso senza tentare ancora l’arrivo."),
    "voto": ("Completa il giuramento", "Continua la ricerca",
             "Continuo la ricerca senza dichiarare ancora adempiuto il giuramento."),
    "combattimento": ("Poni fine allo scontro", "Continua lo scontro",
                      "Resto in combattimento e osservo l’avversario prima di scegliere la prossima mossa."),
}


def fasi(stato):
    """Aggiorna la regia al cambio di fascia, senza richiedere un piano per ogni tacca."""
    risultato = []
    for t in stato.get("ironsworn", {}).get("tracce", []):
        if t.get("tipo") not in AZIONI or t.get("completata") or sessione.voto_in_attesa(t):
            continue
        n = t.get("tacche", 0) // 4
        fase = ("inizio" if n < 4 else "segnali" if n < 7 else
                "possibile conclusione" if n < 9 else "proposta esplicita")
        risultato.append({"nome": t["nome"], "tipo": tracce.nome_tipo(t["tipo"]), "fase": fase})
    return risultato


def percorso(mondo):
    luogo = mondo.get("luogo", "")
    return luogo[len("In viaggio verso "):].strip() if luogo.casefold().startswith("in viaggio verso ") else ""


def candidati(stato, attore):
    gioco = stato.get("ironsworn", {})
    mondo = stato.get("memoria_narrativa", {}).get("mondo", {})
    meta = percorso(mondo)
    lotta = gioco.get("iniziativa", {}).get(attore) in ("personaggio", "nemico", "scelta")
    if not attore or gioco.get("costo_pericolo_in_sospeso") or sessione.tiro_in_attesa(gioco, attore):
        return []
    righe = []
    for t in gioco.get("tracce", []):
        tipo = t["tipo"]
        if tipo not in AZIONI or t.get("completata") or sessione.voto_in_attesa(t):
            continue
        if tipo == "voto" and t.get("proprietario") not in (None, "", attore):
            continue
        if tipo == "viaggio" and (mondo.get("sosta") or (meta and meta.casefold() != t["nome"].casefold())):
            continue
        if tipo == "combattimento":
            if not sessione.puo_finire_lotta(gioco, attore):
                continue
        elif lotta:
            continue
        righe.append(t)
    return righe


def istruzioni(stato, attore):
    righe = candidati(stato, attore)
    if not righe:
        return ""
    dati = [{"id": t["id"], "tipo": tracce.nome_tipo(t["tipo"]), "nome": t["nome"],
             "progresso": tracce.caselle_piene(t)} for t in righe]
    return """
Decisione facoltativa sulle tracce. Considera solo la traccia pertinente alla scena attuale.
0–3: introduci ostacoli e incontri. 4–6: mostra segnali della meta, indizi o aperture.
7–8: suggerisci che potrebbe essere il momento di concludere. 9–10: proponi esplicitamente
il tiro. Per un giuramento occorrono prove concrete che l'impegno sia soddisfatto.
Non narrare né registrare una conclusione prima del tiro di progresso. Durante soste o scontri
segui la situazione immediata. Lascia sempre al giocatore la decisione.
Da 7 in su, se pertinente, descrivi l'occasione e proponi le due alternative in italiano.
Aggiungi solo [AZIONE PROPOSTA: /completa ID] sostituendo ID con quello della traccia.
Dai precedenza a costi o progressi ancora da confermare. Non riproporre subito una scelta rinviata.
Tracce ammesse (dati): """ + json.dumps(dati, ensure_ascii=False) + "\n"


def scegli(stato, attore, azione, ultima):
    """Valida la proposta del DM. Senza marcatore usa solo un contesto univoco."""
    if azione and not azione.startswith("/completa "):
        return None
    mondo = stato.get("memoria_narrativa", {}).get("mondo", {})
    opzioni = []
    for t in candidati(stato, attore):
        tipo = t["tipo"]
        if tracce.caselle_piene(t) < 7 or ultima.endswith(AZIONI[tipo][2]):
            continue
        if azione:
            if azione == "/completa " + t["id"]:
                return t
            continue
        if tipo == "voto":
            continue  # Solo il Narratore può riconoscere l'adempimento nella scena.
        if tipo == "viaggio" and not (percorso(mondo) or t["nome"].casefold() in ultima.casefold()):
            continue
        opzioni.append(t)
    return opzioni[0] if len(opzioni) == 1 else None


def esito_viaggio(stato, traccia):
    if not traccia or traccia["tipo"] != "viaggio":
        return {}
    risultato = traccia.get("esito_completamento", {})
    if risultato.get("mossa") != tracce.MOSSE_CHIUSURA["viaggio"]:
        return {}
    esito = risultato["esito"]["esito"]
    meta = traccia["nome"]
    if esito == dadi.FALLIMENTO:
        return {"mancato_arrivo": meta}
    mondo = stato.setdefault("memoria_narrativa", {}).setdefault("mondo", {})
    mondo.update(luogo=meta, presenti=[], situazione=(
        "Arrivo favorevole" if esito == dadi.COLPO_FORTE else "Arrivo con una complicazione"))
    mondo.pop("sosta", None)
    stato["memoria_narrativa"].pop("scena", None)
    stato["ironsworn"].pop("viaggio_previsto", None)
    return {"arrivo": meta}
