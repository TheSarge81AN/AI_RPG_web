"""Decisioni dopo il tiro che il giocatore può riprendere dalla cronaca."""

from __future__ import annotations

import uuid
from copy import deepcopy
from dataclasses import dataclass

from IRONSWORN import ironsworn_dadi as dadi
from IRONSWORN import ironsworn_dati as dati
from IRONSWORN import ironsworn_mosse as mosse
from IRONSWORN import ironsworn_oracoli as oracoli
from IRONSWORN import ironsworn_personaggio as pgmod
from IRONSWORN import ironsworn_tracce as tracce

FORTE, DEBOLE, FALLIMENTO = dadi.COLPO_FORTE, dadi.COLPO_DEBOLE, dadi.FALLIMENTO
SLANCIO = mosse.SLANCIO
STRESS = mosse.SOPPORTA_STRESS
VIAGGIO = "adventure/undertake_a_journey"
GUARISCI = "adventure/heal"
SOGGIORNA = "relationship/sojourn"
ACCAMPATI = "adventure/make_camp"
GIURAMENTO = "quest/swear_an_iron_vow"
SOPPORTA = (mosse.SOPPORTA_DANNO, STRESS)
LEGAME = ("relationship/forge_a_bond", "relationship/test_your_bond")
DESTINAZIONE = "adventure/reach_your_destination"
LOTTA = "combat/end_the_fight"
FABBRICA_FRECCE = "adventure/secure_an_advantage"
ADEMPI = "quest/fulfill_your_vow"
CERCHIO = "relationship/draw_the_circle"
CONSEGUENZE = ("suffer/face_death", "suffer/face_desolation")
PROVVISTE_FINITE = "suffer/out_of_supply"
BATTUTA_ARRESTO = "suffer/face_a_setback"


@dataclass(frozen=True)
class Opzione:
    chiave: str
    etichetta: str
    effetti: tuple[tuple[str, int], ...] = ()
    testo: str = ""
    campo: str = ""


RISORSE_RIPOSO = (
    Opzione("recuperare", "Recuperare (+1 Salute)", (("health", 1),)),
    Opzione("rifocillarsi", "Rifocillarsi (−1 Provviste, +1 Salute)", (("supply", -1), ("health", 1))),
    Opzione("rilassarsi", "Rilassarsi (+1 Spirito)", (("spirit", 1),)),
    Opzione("concentrarsi", "Concentrarsi (+1 Slancio)", ((SLANCIO, 1),)),
    Opzione("prepararsi", "Prepararsi (+1 al prossimo tiro di viaggio)"),
)
RISORSE_SOGGIORNO = (
    Opzione("riprendersi", "Riprendersi (+2 Salute)", (("health", 2),)),
    Opzione("socializzare", "Socializzare (+2 Spirito)", (("spirit", 2),)),
    Opzione("provviste", "Fare provviste (+2 Provviste)", (("supply", 2),)),
    Opzione("pianificare", "Pianificare (+2 Slancio)", ((SLANCIO, 2),)),
    Opzione("guarire", "Guarire (rimuovi Ferito e ottieni +1 Salute)", (("health", 1),)),
    Opzione("rincuorarsi", "Rincuorarsi (rimuovi Sconvolto e ottieni +1 Spirito)", (("spirit", 1),)),
    Opzione("equipaggiarsi", "Equipaggiarsi (rimuovi Impreparato e ottieni +1 Provviste)", (("supply", 1),)),
    Opzione("aiutare", "Prestare aiuto alla comunità",
            testo="La comunità espone il suo bisogno. Se accetti, puoi fare un nuovo giuramento con +1."),
)
RIMUOVI_CONDIZIONE = {"guarire": "wounded", "rincuorarsi": "shaken", "equipaggiarsi": "unprepared"}
VANTERIE = (
    Opzione("primo-colpo", "Concedi il primo colpo", testo="L’avversario ha l’iniziativa."),
    Opzione("protezioni", "Rinuncia alle protezioni", testo="Niente armatura o scudo. Il nemico infligge +1 danno."),
    Opzione("armi", "Rinuncia alle armi", testo="Nel duello infliggi 1 danno."),
    Opzione("ferisciti", "Ferisciti", testo="Sopporta il Danno (1 danno)."),
    Opzione("fino-alla-morte", "Combatti fino alla morte"),
)
COSTI_LOTTA = (
    Opzione("danno", "Sopporta il Danno", campo="Punti di danno"),
    Opzione("stress", "Sopporta lo Stress", campo="Punti di stress"),
    Opzione("pericolo", "Compare o peggiora un pericolo"),
    Opzione("collaterale", "Qualcosa va perduto o qualcun altro paga il prezzo"),
    Opzione("obiettivo", "Un obiettivo diventa irraggiungibile"),
    Opzione("vendetta", "Qualcuno giura vendetta"),
)
PREZZI = (
    Opzione("ovvio", "Applica la conseguenza più ovvia", campo="Conseguenza (facoltativa)"),
    Opzione("oracolo", "Fai scegliere all’Oracolo",
            campo="Due conseguenze, separate da | (la prima è probabile)"),
    Opzione("tabella", "Tira sulla tabella Paga il Prezzo"),
)


def apri(risultato, comando, riepilogo, **contesto):
    """Costruisce la scelta solo dopo che il tiro e lo Slancio sono definitivi."""
    mossa, esito = risultato.mossa, risultato.esito["esito"]
    testo_esito = contesto.pop("testo_esito", "")
    if contesto.pop("fabbrica_frecce", False) and esito != FALLIMENTO:
        fase = "frecce"
        contesto["ritorna"] = apri(risultato, comando, riepilogo, testo_esito=testo_esito)
    elif mossa == SOGGIORNA and esito != FALLIMENTO:
        fase = "benefici"
    elif mossa == ACCAMPATI and esito != FALLIMENTO:
        fase = "benefici"
    elif mossa == GUARISCI and esito != FALLIMENTO:
        fase = "cura"
    elif mossa == VIAGGIO and esito != FALLIMENTO:
        fase = "tragitto" if esito == FORTE else "tappa"
    elif mossa in SOPPORTA:
        if esito == FORTE:
            fase = "sopporta"
        elif esito == FALLIMENTO and contesto.get("a_zero"):
            fase = "stato_zero"
        else:
            return None
    elif (mossa, esito) in SCELTE_FISSE:
        fase = "scelta"
    elif mossa == LEGAME[1] and esito == FALLIMENTO and contesto.get("legami"):
        fase = "legame_perso"
    elif "paga il prezzo" in testo_esito.casefold():
        fase = "prezzo"
    else:
        return None
    if fase == "prezzo" or (mossa in (*LEGAME, ADEMPI, "relationship/compel") and esito == DEBOLE):
        riepilogo += "\n" + testo_esito
    return {
        "id": uuid.uuid4().hex, "comando": comando, "riepilogo": riepilogo,
        "mossa": mossa, "flusso": mossa, "fase": fase, "esito": esito,
        "scelte": [], **contesto,
    }


SCELTE_FISSE = {
    ("adventure/secure_an_advantage", FORTE): (
        Opzione("mossa", "+1 alla prossima mossa di azione"),
        Opzione("slancio", "Ottieni +2 Slancio", ((SLANCIO, 2),)),
    ),
    (DESTINAZIONE, FORTE): (
        Opzione("mossa", "+1 alla prossima mossa di azione"),
        Opzione("slancio", "Ottieni +1 Slancio", ((SLANCIO, 1),)),
    ),
    (DESTINAZIONE, FALLIMENTO): (
        Opzione("continua", "Continua il viaggio al grado successivo"),
        Opzione("rinuncia", "Abbandona il viaggio"),
    ),
    ("adventure/resupply", DEBOLE): tuple(
        Opzione(str(punti), f"Prendi {punti} Provviste (−{punti} Slancio)" if punti else "Rinuncia alle provviste",
                (("supply", punti), (SLANCIO, -punti)) if punti else ())
        for punti in range(3)
    ),
    ("relationship/compel", FORTE): (
        Opzione("informazioni", "Raccogli Informazioni con +1"),
        Opzione("prosegui", "Prosegui"),
    ),
    ("relationship/compel", DEBOLE): (
        Opzione("informazioni", "Raccogli Informazioni con +1 dopo lo scambio"),
        Opzione("prosegui", "Affronta la richiesta e prosegui"),
    ),
    (CERCHIO, FORTE): VANTERIE,
    (CERCHIO, DEBOLE): VANTERIE,
    **{(mossa, FORTE): (
        Opzione("spirito", "Ottieni +1 Spirito", (("spirit", 1),)),
        Opzione("slancio", "Ottieni +2 Slancio", ((SLANCIO, 2),)),
    ) for mossa in LEGAME},
    **{(mossa, DEBOLE): (
        Opzione("accetta", "Soddisfa la richiesta"),
        Opzione("giura", "Fai un Giuramento di Ferro"),
        Opzione("rifiuta", "Rifiuta e Paga il Prezzo"),
    ) for mossa in LEGAME},
    (LOTTA, DEBOLE): COSTI_LOTTA,
    (GIURAMENTO, FALLIMENTO): (
        Opzione("continua", "Affronta l’ostacolo (−2 Slancio)", ((SLANCIO, -2),)),
        Opzione("rinuncia", "Rinuncia al giuramento"),
    ),
    (ADEMPI, DEBOLE): (
        Opzione("giura", "Fai un nuovo Giuramento di Ferro con +1", campo="Grado e testo del nuovo giuramento"),
        Opzione("prosegui", "Prosegui"),
    ),
    **{(mossa, DEBOLE): (
        Opzione("sacrificio", "Compi un ultimo sacrificio e ritirati"),
        Opzione("giuramento", "Accetta un giuramento Spaventoso o Estremo",
                campo="Grado e testo del giuramento"),
    ) for mossa in CONSEGUENZE},
}


def opzioni(stato, pg, scelta):
    fase, mossa = scelta["fase"], scelta["mossa"]
    if fase == "provviste_finite":
        return tuple(
            Opzione(k, f"Perdi 1 {nome}") for k, nome in
            (("health", "Salute"), ("spirit", "Spirito"), (SLANCIO, "Slancio"))
            if k == SLANCIO or pg["indicatori"][k] > 0
        )
    if fase == "frecce":
        opzioni_frecce = (Opzione("slancio", "Ottieni +1 Slancio", ((SLANCIO, 1),)),)
        if not pg["impatti"].get("unprepared") and pg["indicatori"]["supply"] < pgmod.INDICATORE_MAX:
            opzioni_frecce += (Opzione("provviste", "Ottieni +1 Provviste", (("supply", 1),)),)
        return opzioni_frecce
    if fase == "battuta_arresto":
        risorse = tuple(
            Opzione(risorsa, f"Perdi 1 {pgmod.NOMI_INDICATORI[risorsa]}")
            for risorsa in ("health", "spirit", "supply")
            if pg["indicatori"][risorsa] > scelta["scelte"].count(risorsa)
        )
        tracce_attive = tuple(
            Opzione(f"traccia-{t['id']}", f"Perdi progresso su «{t['nome']}»")
            for t in stato["tracce"]
            if t["tipo"] in ("voto", "viaggio", "combattimento") and not t["completata"] and t["tacche"] > 0
            and (t["tipo"] != "voto" or t.get("proprietario") in ("", None, pg["nome"]))
        )
        return risorse + tracce_attive or (
            Opzione("narrativa", "Conferma una battuta d’arresto narrativa",
                    campo="Conseguenza se mancano risorse e tracce (facoltativa)"),
        )
    if fase == "prezzo":
        return PREZZI
    if fase == "gravita_prezzo":
        tipo = scelta["costo_prezzo"]
        return tuple(Opzione(str(n), f"Sopporta {n} {'danni' if tipo == 'danno' and n > 1 else tipo}")
                     for n in range(1, 6))
    if fase == "legame_perso":
        return tuple(Opzione(f"legame-{indice}", f"Cancella il legame con «{nome}»")
                     for indice, nome in enumerate(pg.get("legami", []))) + (
            Opzione("non-registrato", "Il legame perso non era registrato"),
        )
    if fase == "sopporta":
        risorsa = "health" if mossa == mosse.SOPPORTA_DANNO else "spirit"
        recuperabile = pg["indicatori"][risorsa] > 0 and not pg["impatti"].get(pgmod.INDICATORE_BLOCCATO_DA[risorsa])
        return (Opzione("slancio", "Ottieni +1 Slancio", ((SLANCIO, 1),)),) + (
            (Opzione("recupero", f"Recupera +1 {pgmod.NOMI_INDICATORI[risorsa]} (−1 Slancio)",
                     ((SLANCIO, -1), (risorsa, 1))),) if recuperabile else ()
        )
    if fase == "stato_zero":
        condizioni = ("wounded", "maimed") if mossa == mosse.SOPPORTA_DANNO else ("shaken", "corrupted")
        return tuple(Opzione(c, f"Segna {pgmod.NOMI_IMPATTI[c]}") for c in condizioni if not pg["impatti"][c]) + (
            Opzione("tabella", "Tira sulla tabella delle conseguenze"),
        )
    if fase == "tragitto":
        return (
            Opzione("prudente", "Segna progresso"),
            Opzione("veloce", "Segna progresso, +1 Slancio e −1 Provviste"),
        )
    if fase == "tappa":
        previsto = stato.get("viaggio_previsto") or {}
        aperti = [
            t for t in stato["tracce"] if t["tipo"] == "viaggio" and not t["completata"]
            and (not scelta.get("legame") or not t["tacche"])
        ]
        consigliato = previsto.get("nuovo") is False and len(aperti) == 1
        viaggi = tuple(
            Opzione(f"traccia-{t['id']}", f"Segna la tappa su «{t['nome']}»" + (" (consigliato)" if consigliato else ""))
            for t in aperti
        )
        destinazione = previsto.get("destinazione", "") if previsto.get("nuovo") else ""
        etichetta = ("Nuovo viaggio" + (f" verso «{destinazione}»" if destinazione else "")
                     + ": tira il rango e segna la prima tappa")
        campo = f"Nome del viaggio (vuoto: «{destinazione}»)" if destinazione else "Nome del viaggio"
        return viaggi + (Opzione("nuovo", etichetta, campo=campo),)
    if fase == "rango_viaggio":
        return (Opzione("conferma", "Crea il viaggio e segna la prima tappa"),)
    if fase == "cura":
        return (Opzione("cura", "Applica la cura"),) if scelta["esito"] == FORTE else (
            Opzione("slancio", "Applica la cura (−1 Slancio)", ((SLANCIO, -1),)),
            Opzione("provviste", "Applica la cura (−1 Provviste)", (("supply", -1),)),
        )
    if fase == "benefici":
        riposo = RISORSE_SOGGIORNO if mossa == SOGGIORNA else RISORSE_RIPOSO
        disponibili = []
        da_rimuovere = {RIMUOVI_CONDIZIONE.get(chiave) for chiave in scelta["scelte"]}
        for voce in riposo:
            condizione = RIMUOVI_CONDIZIONE.get(voce.chiave)
            if condizione and not pg["impatti"].get(condizione):
                continue
            if (not condizione and any(
                delta > 0 and pg["impatti"].get(pgmod.INDICATORE_BLOCCATO_DA.get(risorsa))
                and pgmod.INDICATORE_BLOCCATO_DA.get(risorsa) not in da_rimuovere
                for risorsa, delta in voce.effetti
            )):
                continue
            if voce.chiave not in scelta["scelte"]:
                disponibili.append(voce)
        if scelta.get("gruppo"):
            disponibili.append(Opzione("passa", "Termina le tue scelte di recupero"))
        return tuple(disponibili)
    if fase == "focus":
        selezionate = [voce for voce in RISORSE_SOGGIORNO if voce.chiave in scelta["scelte"] and voce.effetti]
        return (Opzione("conferma", "Conferma i recuperi scelti"),) + tuple(
            Opzione(voce.chiave, f"Concentrati su {voce.etichetta.split(' (')[0]} e tira Cuore")
            for voce in selezionate
        )
    opzioni_fisse = SCELTE_FISSE[mossa, scelta["esito"]]
    if mossa == "adventure/resupply":
        mancanti = 0 if pg["impatti"].get("unprepared") else pgmod.INDICATORE_MAX - pg["indicatori"]["supply"]
        return tuple(voce for voce in opzioni_fisse if int(voce.chiave) <= mancanti)
    if mossa == LEGAME[0] and scelta["esito"] == FORTE:
        return tuple(Opzione(voce.chiave, voce.etichetta, voce.effetti, campo="Nome della persona o comunità")
                     for voce in opzioni_fisse)
    if mossa == LEGAME[1] and scelta["esito"] == DEBOLE:
        return tuple(Opzione(voce.chiave, voce.etichetta, campo="Nome del legame da cancellare (se registrato)")
                     if voce.chiave == "rifiuta" else voce for voce in opzioni_fisse)
    if mossa == CERCHIO:
        return (Opzione("conferma", "Conferma le vanterie"),) + tuple(
            voce for voce in opzioni_fisse if voce.chiave not in scelta["scelte"]
        )
    return opzioni_fisse


def _bonus(stato, pg, destinazione):
    stato.setdefault("bonus_mossa", {}).setdefault(pg["nome"], []).append(destinazione)


def bonus_mossa(stato, pg, destinazione):
    return sum(consentita in ("*", destinazione) for consentita in stato.get("bonus_mossa", {}).get(pg["nome"], ()))


def consuma_bonus(stato, pg, destinazione):
    bonus = stato.get("bonus_mossa", {}).get(pg["nome"], [])
    bonus[:] = [consentita for consentita in bonus if consentita not in ("*", destinazione)]


def _nuova_traccia(pg, tipo, testo, *, fardello=False):
    grado, _, nome = testo.strip().partition(" ")
    rango = tracce.normalizza_rango(grado)
    if not nome.strip() or len(nome) > 120:
        raise ValueError("Indica il grado e un nome di massimo 120 caratteri.")
    if fardello and rango not in ("formidable", "extreme"):
        raise ValueError("Scegli un giuramento Spaventoso o Estremo.")
    return tracce.nuova_traccia(tipo, nome, rango, pg["nome"])


def _segna_tappa(pg, scelta, t, righe):
    tracce.segna_progresso(t)
    righe.append("Progresso registrato: " + tracce.descrivi(t, mostra_id=False))
    if scelta.get("veloce"):
        righe.append(mosse.applica_effetto(pg, SLANCIO, 1))
    if scelta.get("veloce") or scelta["esito"] == DEBOLE:
        righe.append(mosse.applica_effetto(pg, "supply", -1))


def _prossima(scelta, fase, testo):
    scelta["fase"] = fase
    scelta["id"] = uuid.uuid4().hex
    scelta["riepilogo"] += f"\n{testo}"
    return scelta["riepilogo"], False


def _recupera(stato, pg, scelte, repertorio, focus="", aggiunta=0):
    righe = []
    for voce in sorted(repertorio, key=lambda voce: voce.chiave not in RIMUOVI_CONDIZIONE):
        if voce.chiave not in scelte or (voce.chiave == focus and aggiunta < 0):
            continue
        righe.append(voce.etichetta)
        condizione = RIMUOVI_CONDIZIONE.get(voce.chiave)
        if condizione:
            pgmod.imposta_impatto(pg, condizione, False)
            righe.append(f"Debolezza rimossa: {pgmod.NOMI_IMPATTI[condizione]}.")
        for risorsa, delta in voce.effetti:
            righe.append(mosse.applica_effetto(pg, risorsa, delta + (aggiunta if voce.chiave == focus else 0)))
        if voce.chiave == "prepararsi":
            _bonus(stato, pg, VIAGGIO)
        if voce.chiave == "aiutare":
            _bonus(stato, pg, GIURAMENTO)
        if voce.testo:
            righe.append(voce.testo)
    return righe


def _prezzo(scelta, voce, testo, rng):
    if voce.chiave == "oracolo":
        prima, separatore, seconda = testo.partition("|")
        if not separatore or not prima.strip() or not seconda.strip():
            raise ValueError("Indica due conseguenze separate da |.")
        esito = oracoli.chiedi_oracolo("probabile", rng)
        return f"Oracolo (d100 {esito['tiro']}): {(prima if esito['si'] else seconda).strip()}"
    if voce.chiave == "tabella":
        esito = oracoli.tira_oracolo("moves/pay_the_price", rng)
        tiri = [esito["tiro"]]
        righe = [f"Paga il Prezzo (d100 {esito['tiro']}): {esito['testo']}"]
        for _ in range(2 if esito["tiro"] >= 99 else int(esito["tiro"] <= 2)):
            nuovo = oracoli.tira_oracolo("moves/pay_the_price", rng)
            tiri.append(nuovo["tiro"])
            righe.append(f"Nuovo tiro (d100 {nuovo['tiro']}): {nuovo['testo']}")
        # Due esiti uguali aggravano lo stesso costo, senza un secondo addebito.
        costi = dict.fromkeys("danno" if tiro <= 68 else "stress" for tiro in tiri if 60 <= tiro <= 76)
        for tipo in reversed(costi):
            scelta["ritorna"] = {
                "comando": scelta["comando"], "mossa": "fate/pay_the_price",
                "flusso": "fate/pay_the_price", "fase": "gravita_prezzo",
                "costo_prezzo": tipo, "scelte": [], "ritorna": scelta.get("ritorna"),
            }
        return "\n".join(righe)
    return "Prezzo scelto: " + (testo or "Il DM applica la conseguenza più coerente con la scena.")


def risolvi(stato, pg, scelta, voce, testo, rng):
    """Restituisce il riepilogo e indica se la decisione è terminata."""
    mossa, fase = scelta["mossa"], scelta["fase"]
    chiave = voce.chiave
    righe = [f"Scelta: {voce.etichetta}."]
    if fase == "provviste_finite":
        righe.append(mosse.applica_effetto(pg, chiave, -1))
        scelta["punti"] -= 1
        if scelta["punti"]:
            return _prossima(scelta, fase, f"{righe[-1]}. Restano {scelta['punti']} punti da compensare.")
    elif fase == "battuta_arresto":
        if chiave.startswith("traccia-"):
            t = tracce.trova_traccia(stato["tracce"], chiave.removeprefix("traccia-"))
            prima = t["tacche"]
            tracce.segna_tacche(t, -tracce.RANGHI[t["rango"]][1] * scelta["punti"])
            righe.append(f"Perse {prima - t['tacche']} tacche su «{t['nome']}». "
                         + tracce.descrivi(t, mostra_id=False))
        else:
            if chiave == "narrativa":
                righe.append(testo or "Il DM descrive la battuta d’arresto per i punti senza risorse o tracce disponibili.")
            else:
                scelta["scelte"].append(chiave)
                restano = scelta["punti"] - len(scelta["scelte"])
                if restano:
                    return _prossima(scelta, fase, f"{voce.etichetta} in attesa di conferma. "
                                     f"Restano {restano} punti da assegnare, oppure scegli una traccia.")
            for risorsa in dict.fromkeys(scelta["scelte"]):
                righe.append(mosse.applica_effetto(pg, risorsa, -scelta["scelte"].count(risorsa)))
        stato["registro"].append({"attore": pg["nome"], "mossa": mossa, "nome": dati.nome_mossa(mossa),
                                 "esito": None, "effetti": righe})
    elif fase == "prezzo":
        righe.append(_prezzo(scelta, voce, testo, rng))
        if mossa == LOTTA and scelta.get("traccia"):
            tracce.trova_traccia(stato["tracce"], scelta["traccia"])["completata"] = True
    elif fase == "legame_perso":
        if chiave != "non-registrato":
            indice = int(chiave.removeprefix("legame-"))
            nome = pg["legami"].pop(indice)
            pg["legacy"]["bonds"] = max(0, pg["legacy"].get("bonds", 0) - 1)
            righe.append(f"Legame cancellato con «{nome}».")
        return _prossima(scelta, "prezzo", "\n".join(righe))
    elif fase == "benefici":
        if chiave != "passa":
            scelta["scelte"].append(chiave)
        limite = (2 if scelta["esito"] == FORTE else 1) + int(scelta.get("legame", False))
        if chiave != "passa" and len(scelta["scelte"]) < limite and opzioni(stato, pg, scelta):
            return _prossima(scelta, "benefici", f"Scelta: {voce.etichetta}. Scegli un’altra opzione.")
        if mossa == SOGGIORNA and any(v.effetti and v.chiave in scelta["scelte"] for v in RISORSE_SOGGIORNO):
            return _prossima(scelta, "focus", f"Scelta: {voce.etichetta}. Conferma o concentrati su un recupero.")
        righe.extend(_recupera(stato, pg, scelta["scelte"], RISORSE_SOGGIORNO if mossa == SOGGIORNA else RISORSE_RIPOSO))
    elif fase == "focus":
        aggiunta = 0
        if chiave != "conferma":
            esito = dadi.tiro_azione(pg["statistiche"]["heart"], int(scelta.get("legame", False)), pg["slancio"], rng)
            if esito.slancio_bruciato:
                valore = pgmod.brucia_slancio(pg)
                righe.append(f"Slancio bruciato ({valore} → {pg['slancio']}).")
            aggiunta = {FORTE: 2, DEBOLE: 1, FALLIMENTO: -1}[esito.esito]
            righe.append(f"Recupero mirato: {esito.punteggio} contro {esito.sfida[0]} e {esito.sfida[1]}, {esito.descrizione}.")
            if aggiunta < 0:
                righe.append("Perdi il beneficio dell’opzione su cui ti sei concentrato.")
        righe.extend(_recupera(stato, pg, scelta["scelte"], RISORSE_SOGGIORNO, chiave, aggiunta))
    elif fase == "cura":
        for risorsa, delta in voce.effetti:
            righe.append(mosse.applica_effetto(pg, risorsa, delta))
        destinatario = stato["personaggi"][scelta.get("destinatario", pg["nome"])]
        if destinatario["impatti"].get("wounded"):
            pgmod.imposta_impatto(destinatario, "wounded", False)
            righe.append(f"Ferito rimosso per {destinatario['nome']}.")
        righe.append(f"{destinatario['nome']}: " + mosse.applica_effetto(destinatario, "health", 2))
    elif fase == "stato_zero":
        if chiave != "tabella":
            pgmod.imposta_impatto(pg, chiave)
        else:
            tabella = "moves/endure_harm" if mossa == mosse.SOPPORTA_DANNO else "moves/endure_stress"
            esito = oracoli.tira_oracolo(tabella, rng)
            righe.append(f"d100 {esito['tiro']}: {esito['testo']}")
    elif fase == "frecce":
        righe.extend(mosse.applica_effetto(pg, risorsa, delta) for risorsa, delta in voce.effetti)
    elif fase == "tragitto":
        scelta["veloce"] = chiave == "veloce"
        return _prossima(scelta, "tappa", f"Scelta: {voce.etichetta}. Seleziona la traccia del viaggio.")
    elif fase == "tappa":
        if chiave == "nuovo":
            previsto = stato.get("viaggio_previsto") or {}
            nome = tracce.normalizza_nome(testo) or (previsto.get("destinazione", "") if previsto.get("nuovo") else "")
            if not nome or len(nome) > 120:
                raise ValueError("Indica il nome del viaggio, di massimo 120 caratteri.")
            # Il tiro precede ogni modifica: con i dadi manuali un tiro mancante non lascia tracce a metà.
            tiro, rango = tracce.tira_rango_viaggio(rng)
            stato.pop("viaggio_previsto", None)
            scelta["viaggio_nuovo"] = {"nome": nome, "rango": rango, "tiro": tiro}
            return _prossima(
                scelta, "rango_viaggio",
                f"Rango proposto per «{nome}»: {tracce.RANGHI[rango][0]} (d100 {tiro}).",
            )
        t = tracce.trova_traccia(stato["tracce"], chiave.removeprefix("traccia-"))
        stato.pop("viaggio_previsto", None)
        _segna_tappa(pg, scelta, t, righe)
    elif fase == "rango_viaggio":
        nuovo = scelta["viaggio_nuovo"]
        t = next((x for x in stato["tracce"] if x["tipo"] == "viaggio" and not x["completata"]
                  and x["nome"].casefold() == nuovo["nome"].casefold()), None)
        if t is None:
            t = tracce.nuova_traccia("viaggio", nuovo["nome"], nuovo["rango"], pg["nome"])
            stato["tracce"].append(t)
        else:
            righe.append(f"Il viaggio «{t['nome']}» è già aperto: la tappa va su quella traccia.")
        _segna_tappa(pg, scelta, t, righe)
    else:
        return _risolvi_opzione_fissa(stato, pg, scelta, voce, testo, rng, righe)
    for risorsa, delta in voce.effetti if fase == "sopporta" else ():
        righe.append(mosse.applica_effetto(pg, risorsa, delta))
    return scelta["riepilogo"] + "\n" + "\n".join(righe), True


def _risolvi_opzione_fissa(stato, pg, scelta, voce, testo, rng, righe):
    mossa, esito, chiave = scelta["mossa"], scelta["esito"], voce.chiave
    t = tracce.trova_traccia(stato["tracce"], scelta["traccia"]) if scelta.get("traccia") else None
    if mossa == LEGAME[0] and esito == FORTE:
        if not testo:
            raise ValueError("Indica la persona o la comunità con cui crei il legame.")
        legami = pg.setdefault("legami", [])
        if all(nome.casefold() != testo.casefold() for nome in legami):
            legami.append(testo)
            pg["legacy"]["bonds"] = min(tracce.TACCHE_TRACCIA, pg["legacy"].get("bonds", 0) + 1)
            righe.append(f"Legame registrato con «{testo}».")
    if mossa == "adventure/resupply":
        punti = min(int(chiave), pgmod.INDICATORE_MAX - pg["indicatori"]["supply"])
        if punti and not pg["impatti"].get("unprepared"):
            righe.extend((mosse.applica_effetto(pg, "supply", punti), mosse.applica_effetto(pg, SLANCIO, -punti)))
    else:
        righe.extend(mosse.applica_effetto(pg, risorsa, delta) for risorsa, delta in voce.effetti)
    if chiave == "mossa":
        _bonus(stato, pg, "*")
    if chiave == "informazioni":
        _bonus(stato, pg, "adventure/gather_information")
    if mossa == ADEMPI and chiave == "giura":
        risultato, giuramento, descrizione = _giura(stato, pg, testo, rng, bonus=1)
        righe.extend(descrizione)
        if risultato.esito["esito"] == FALLIMENTO:
            scelta.update(mossa=GIURAMENTO, esito=FALLIMENTO, traccia=giuramento["id"])
            return _prossima(scelta, "scelta", "\n".join(righe))
    if mossa == DESTINAZIONE and esito == FALLIMENTO:
        t["completata"] = chiave == "rinuncia"
        if chiave == "continua":
            ranghi = list(tracce.RANGHI)
            t["rango"] = ranghi[min(ranghi.index(t["rango"]) + 1, len(ranghi) - 1)]
            t["tacche"] = min(4, t["tacche"])
            righe.append(tracce.descrivi(t, mostra_id=False))
    if mossa == LOTTA:
        if chiave in ("danno", "stress"):
            esito_costo = subisci(pg, chiave, testo, rng)
            t["completata"] = True
            righe.extend(esito_costo.effetti)
            righe.append(esito_costo.testo)
            if prossimo := apri(esito_costo, scelta["comando"], "", a_zero=pg["indicatori"][
                "health" if chiave == "danno" else "spirit"
            ] == 0):
                scelta["mossa"] = prossimo["mossa"]
                scelta["esito"] = prossimo["esito"]
                return _prossima(scelta, prossimo["fase"], "\n".join(righe))
        else:
            t["completata"] = True
    if mossa == LEGAME[1] and esito == DEBOLE and chiave == "rifiuta":
        legami = pg.get("legami", [])
        nome = next((nome for nome in legami if nome.casefold() == testo.casefold()), None)
        if testo and nome is None:
            raise ValueError("Il legame indicato non è presente nella scheda.")
        if nome:
            legami.remove(nome)
            pg["legacy"]["bonds"] = max(0, pg["legacy"].get("bonds", 0) - 1)
            righe.append(f"Legame cancellato con «{nome}».")
    if mossa in LEGAME and esito == DEBOLE and chiave == "rifiuta":
        return _prossima(scelta, "prezzo", "\n".join(righe))
    if mossa == GIURAMENTO and chiave == "rinuncia":
        stress = list(tracce.RANGHI).index(t["rango"]) + 1
        esito_costo = subisci(pg, "stress", str(stress), rng)
        t["completata"] = True
        t["decisione_fallimento"] = "rinuncia"
        righe.extend(esito_costo.effetti)
        righe.append(esito_costo.testo)
        if prossimo := apri(esito_costo, scelta["comando"], "", a_zero=pg["indicatori"]["spirit"] == 0):
            scelta["mossa"] = prossimo["mossa"]
            scelta["esito"] = prossimo["esito"]
            return _prossima(scelta, prossimo["fase"], "\n".join(righe))
    if mossa in CONSEGUENZE:
        if chiave == "sacrificio":
            righe.append(mosse.muori(pg).testo)
        else:
            risultato, giuramento, descrizione = _giura(stato, pg, testo, rng, fardello=True)
            righe.extend(descrizione)
            if risultato.esito["esito"] == FALLIMENTO:
                giuramento["completata"] = True
                righe.extend(mosse.muori(pg).effetti)
            else:
                impatto = "cursed" if mossa == CONSEGUENZE[0] else "tormented"
                pgmod.imposta_impatto(pg, impatto)
                giuramento["fardello"] = impatto
                righe.append(f"Fardello segnato: {pgmod.NOMI_IMPATTI[impatto]}.")
    if mossa == CERCHIO and chiave != "conferma":
        if chiave == "ferisciti":
            costo = subisci(pg, "danno", "1", rng)
            righe.extend(costo.effetti)
            righe.append(costo.testo)
            if prossimo := apri(costo, scelta["comando"], "", a_zero=pg["indicatori"]["health"] == 0):
                continuazione = deepcopy(scelta)
                continuazione["scelte"].append(chiave)
                if esito == FORTE and len(continuazione["scelte"]) < 3:
                    scelta["ritorna"] = continuazione
                scelta["mossa"] = prossimo["mossa"]
                scelta["esito"] = prossimo["esito"]
                righe.append(mosse.applica_effetto(pg, SLANCIO, 1))
                return _prossima(scelta, prossimo["fase"], "\n".join(righe))
        righe.append(mosse.applica_effetto(pg, SLANCIO, 1))
        if voce.testo:
            righe.append(voce.testo)
        scelta["scelte"].append(chiave)
        if esito == FORTE and len(scelta["scelte"]) < 3:
            return _prossima(scelta, "scelta", "\n".join(righe))
    return scelta["riepilogo"] + "\n" + "\n".join(righe), True


def _giura(stato, pg, testo, rng, *, bonus=0, fardello=False):
    giuramento = _nuova_traccia(pg, "voto", testo, fardello=fardello)
    chiave = f"{pg['nome'].casefold()}|{giuramento['rango']}|{giuramento['nome'].casefold()}"
    if any(t.get("chiave_voto") == chiave and not t["completata"] for t in stato["tracce"]):
        raise ValueError("Esiste già un giuramento aperto con questo nome e grado.")
    risultato = mosse.risolvi_azione(pg, GIURAMENTO, "heart", bonus + bonus_mossa(stato, pg, GIURAMENTO), rng=rng)
    consuma_bonus(stato, pg, GIURAMENTO)
    giuramento["chiave_voto"] = chiave
    stato["tracce"].append(giuramento)
    stato["registro"].append({"attore": pg["nome"], **risultato.per_registrazione()})
    tiro = risultato.esito
    righe = [
        "Giuramento di ferro: " + tracce.descrivi(giuramento, mostra_id=False),
        f"Dado azione d6 {tiro['dado_azione']} → punteggio {tiro['punteggio']} contro dadi sfida "
        f"{tiro['sfida'][0]} e {tiro['sfida'][1]}: {dadi.NOMI_ESITO[tiro['esito']]}.",
        *risultato.effetti,
    ]
    return risultato, giuramento, righe


def subisci(pg, tipo, testo, rng):
    if not testo.isdecimal() or int(testo) < 1:
        raise ValueError("Indica la gravità della conseguenza in punti, almeno 1.")
    aggiornato = deepcopy(pg)
    if tipo == "danno":
        risultato = mosse.risolvi_endure_harm(aggiornato, int(testo), rng=rng, rinvia_scelta=True)
    else:
        risultato = mosse.risolvi_resistenza_stress(aggiornato, int(testo), rng, rinvia_scelta=True)
    pg.update(aggiornato)
    return risultato
