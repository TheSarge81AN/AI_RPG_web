"""Sessione Ironsworn: stato serializzabile, comandi testuali e istruzioni per il DM AI."""

from __future__ import annotations

import random
import shlex
import uuid
from copy import deepcopy
from typing import Optional

from IRONSWORN import ironsworn_dati as dati
from IRONSWORN import ironsworn_mosse as mosse
from IRONSWORN import ironsworn_oracoli as oracoli
from IRONSWORN import ironsworn_personaggio as pgmod
from IRONSWORN import ironsworn_scelte as scelte
from IRONSWORN import ironsworn_tracce as tracce

AIUTO = (
    "Comandi Ironsworn:\n"
    "/scheda — mostra la scheda\n"
    "/inventario o /zaino — mostra l'equipaggiamento del personaggio selezionato\n"
    "/modalita interattiva|classica — nella web app, scegli i tiri manuali o automatici\n"
    "/mosse — elenca le mosse\n"
    "/morte — segna il personaggio come morto e lo manda nel cimitero\n"
    "/danno <n> [salute|slancio] [ferito|mutilato|tabella] — Sopporta il Danno\n"
    "/stress <n> — Sopporta lo Stress\n"
    "/prezzo — scegli come risolvere Paga il Prezzo\n"
    "/riprendi — riprova la narrazione web dell’ultimo esito, senza ritirare\n"
    "/sceltamossa — riapri la scelta dopo il tiro\n"
    "/mossa <nome> [statistica] [+bonus] — tira una mossa con tiro di azione\n"
    "/mossa Soggiorna cuore [con-legame] [con-alleati] — recupera in una comunità\n"
    "/mossa Intraprendi un Viaggio ingegno [con-legame] — +1 solo alla partenza da una comunità legata\n"
    "/mossa Accampati provviste [con-alleati] — recupera all’aperto\n"
    '/mossa Guarisci "su=Nome" — cura un alleato. Ometti il destinatario per curare te stesso\n'
    "/mossa Colpisci felino — manda il leone all’attacco se la sua seconda abilità è sbloccata\n"
    "/mossa Colpisci arco o /mossa Scontrati arco — attacca con l’arco usando Scatto\n"
    "/mossa Colpisci arciere — usa la raffica di Arciere (1 Provvista, una volta per scontro)\n"
    "/mossa Rifornisciti cacciando — terza abilità di Arciere, +1 al tiro e +1 Slancio con un successo\n"
    "/slancio [brucia|mantieni] — riprendi o risolvi un tiro in sospeso\n"
    "/costopericolo — riapri la scelta del costo di «Affronta un Pericolo»\n"
    "/sceltacombattimento — riapri la scelta di combattimento in sospeso\n"
    "/sceltasoggiorno — riapri la scelta di recupero di Soggiorna\n"
    "/oracolo <tabella> — tira su una tabella (es. action, theme, pay_the_price)\n"
    "/si <probabilita> — domanda sì/no (quasi_certo, probabile, 50/50, improbabile, poco_probabile)\n"
    "/giuramento <grado> <testo> — fai un giuramento di ferro (preoccupante, pericoloso, spaventoso, estremo, epico)\n"
    "/traccia <tipo> <grado> <nome> — crea una traccia (viaggio, combattimento, legame, altro)\n"
    "/tracce — elenca le tracce\n"
    "/segna <traccia> [n] — segna progresso\n"
    "/completa <traccia> [mossa] — tiro di progresso (per un giuramento: Adempi al Tuo Giuramento)\n"
    "/esitogiuramento <traccia> rinnova|rinuncia — scegli dopo un giuramento fallito"
)

COSTI_PERICOLO = {
    "slancio": "Subisci una complicazione o perdi il vantaggio (−1 Slancio)",
    "salute": "Subisci 1 danno e tira Sopporta il Danno",
    "spirito": "Subisci 1 stress e tira Sopporta lo Stress",
    "scorte": "Sacrifica risorse (−1 Provviste)",
}
SCELTE_COMBATTIMENTO = {
    "combat/clash": {"slancio": "Ottieni +1 Slancio", "danno": "Infliggi +1 danno"},
    "combat/enter_the_fray": {"slancio": "Ottieni +2 Slancio", "iniziativa": "Prendi l’iniziativa"},
}
SOGGIORNA = "relationship/sojourn"
SCELTE_SOGGIORNO = {
    "riprendersi": ("Riprendersi (+2 Salute)", "health", 2, None),
    "socializzare": ("Socializzare (+2 Spirito)", "spirit", 2, None),
    "provviste": ("Fare provviste (+2 Provviste)", "supply", 2, None),
    "pianificare": ("Pianificare (+2 Slancio)", None, 2, None),
    "guarire": ("Guarire (rimuovi Ferito e ottieni +1 Salute)", "health", 1, "wounded"),
    "rincuorarsi": ("Rincuorarsi (rimuovi Sconvolto e ottieni +1 Spirito)", "spirit", 1, "shaken"),
    "equipaggiarsi": ("Equipaggiarsi (rimuovi Impreparato e ottieni +1 Provviste)", "supply", 1, "unprepared"),
    "aiutare": ("Prestare aiuto alla comunità", None, 0, None),
}
COMANDI_SCELTA_MOSSA = ("costopericolo", "sceltacombattimento", "sceltasoggiorno", "sceltamossa")
_STATISTICHE_COMANDO = {etichetta.casefold(): chiave for chiave, etichetta in
                       (pgmod.NOMI_STAT | pgmod.NOMI_INDICATORI).items()}
_STATISTICHE_COMANDO.update({"agilità": "edge", "astuzia": "wits", "scorte": "supply"})


def canonico_comando(nome: str) -> str:
    nome = nome.casefold()
    return {"voto": "giuramento", "esitovoto": "esitogiuramento"}.get(nome, nome)


def nuovo_stato() -> dict:
    return {
        "personaggi": {},
        "tracce": [],
        "registro": [],
        "tiro_in_sospeso": {},
        "costo_pericolo_in_sospeso": {},
        "bonus_mossa": {},
        "raffiche_arciere": {},
        "iniziativa": {},
    }


def aggiungi_personaggio(stato: dict, pg: dict) -> None:
    if pg["nome"] in stato["personaggi"]:
        raise ValueError("Esiste già un personaggio con questo nome.")
    stato["personaggi"][pg["nome"]] = pg


def _formatta(r: mosse.RisultatoMossa) -> str:
    e = r.esito
    righe = [f"{r.nome}: {' '.join(r.note)}"]
    if e:
        dado = f"Dado azione d6 {e['dado_azione']}" if e["dado_azione"] is not None else ""
        if e.get("dado_azione_annullato"):
            dado += " (annullato dallo Slancio negativo)"
        if dado:
            dado += " → "
        annullati = [str(d) for d in e["sfida"] if d < (e.get("slancio_usato") or 0)]
        effetto_slancio = f" (annullati dallo Slancio: {', '.join(annullati)})" if annullati else ""
        righe.append(
            f"{dado}punteggio {e['punteggio']} contro dadi sfida {e['sfida'][0]} e {e['sfida'][1]}{effetto_slancio}: "
            f"{mosse.dadi.NOMI_ESITO[e['esito']]}{' (dadi doppi)' if e['coincidenza'] else ''}"
        )
    righe.extend(f"• {x}" for x in r.effetti)
    if r.testo:
        righe.append(r.testo)
    return "\n".join(righe)


def _parse_mossa(argomenti: list[str]) -> tuple[str, Optional[str], int, bool]:
    brucia, bonus, scelta, nome = False, 0, None, []
    for a in argomenti:
        b = a.lower()
        if b == "brucia":
            brucia = True
        elif b.startswith(("+", "-")) and b[1:].isdigit():
            bonus += int(b)
        elif b in dati.STATISTICHE or b in pgmod.INDICATORI or b in _STATISTICHE_COMANDO:
            scelta = _STATISTICHE_COMANDO.get(b, b)
        else:
            nome.append(a)
    return " ".join(nome), scelta, bonus, brucia


def tiro_in_attesa(stato, attore):
    pending = stato.get("tiro_in_sospeso", {}).get(attore, {})
    return pending if "comando" in pending else None


def _aggiorna_iniziativa(stato, attore, risultato):
    iniziativa = stato.setdefault("iniziativa", {})
    mossa, esito = risultato.mossa, risultato.esito["esito"]
    if mossa in ("combat/battle", scelte.LOTTA):
        iniziativa[attore] = "fuori"
    elif mossa == "combat/enter_the_fray" and esito == mosse.dadi.COLPO_DEBOLE:
        iniziativa[attore] = "scelta"
    elif mossa in (*mosse.MOSSE_ATTACCO_CON_ARCO, "combat/enter_the_fray") or iniziativa.get(attore) in (
        "personaggio", "nemico",
    ):
        iniziativa[attore] = "personaggio" if esito == mosse.dadi.COLPO_FORTE else "nemico"


def comando_tiro_in_attesa(pending):
    return "ritiroarciere" if pending.get("fase") == "ritiro_arciere" else "slancio"


def scelta_mossa_in_attesa(stato, attore):
    # La chiave storica accoglie tutte le scelte di una mossa in sospeso.
    return stato.get("costo_pericolo_in_sospeso", {}).get(attore)


def comando_scelta_mossa(scelta):
    if scelta.get("flusso") == SOGGIORNA:
        return "sceltasoggiorno"
    if scelta.get("flusso"):
        return "sceltamossa"
    if scelta.get("mossa") == SOGGIORNA:
        return "sceltasoggiorno"
    return "sceltacombattimento" if scelta.get("mossa") in SCELTE_COMBATTIMENTO else "costopericolo"


def opzioni_scelta_mossa(scelta, pg, stato=None):
    if scelta.get("flusso"):
        return {voce.chiave: voce.etichetta for voce in scelte.opzioni(stato, pg, scelta)}
    if scelta.get("mossa") == SOGGIORNA:
        opzioni = {}
        for chiave, (etichetta, indicatore, _, condizione) in SCELTE_SOGGIORNO.items():
            impatto = pgmod.INDICATORE_BLOCCATO_DA.get(indicatore)
            disponibile = pg["impatti"].get(condizione) if condizione else not pg["impatti"].get(impatto)
            if disponibile:
                opzioni[chiave] = etichetta
        return opzioni
    return SCELTE_COMBATTIMENTO.get(scelta.get("mossa"), COSTI_PERICOLO)


def voto_in_attesa(traccia):
    esito = traccia.get("esito_completamento") or {}
    return (traccia["tipo"] == "voto" and not traccia.get("decisione_fallimento")
            and esito.get("mossa") == "quest/fulfill_your_vow"
            and (esito.get("esito") or {}).get("esito") == mosse.dadi.FALLIMENTO)


def puo_finire_lotta(stato, attore):
    if stato.get("costo_pericolo_in_sospeso") or tiro_in_attesa(stato, attore):
        return False
    if stato.get("iniziativa", {}).get(attore) != "personaggio":
        return False
    for evento in reversed(stato["registro"]):
        if evento.get("attore") == attore and evento.get("esito"):
            return evento["esito"]["esito"] == mosse.dadi.COLPO_FORTE
    return False


def _condividi_provviste(stato, pg, prima, comando, output):
    valore = pg["indicatori"]["supply"]
    costo = pg.pop("costo_provviste", 0)
    if pg.get("morto") or (prima == valore and not costo):
        return output
    pending = stato["costo_pericolo_in_sospeso"]
    pgmod.condividi_provviste(stato["personaggi"].values(), valore)
    if not valore:
        output += "\nProvviste finite. Il gruppo segna Impreparato."
        if costo:
            output += f" Compensa {costo} punti scegliendo tra Salute, Spirito e Slancio."
        elif pg["nome"] in pending:
            pending[pg["nome"]]["riepilogo"] = output
    if not costo:
        return output
    gruppo = uuid.uuid4().hex
    for nome, alleato in stato["personaggi"].items():
        if not alleato.get("morto"):
            pending[nome] = {
                "id": uuid.uuid4().hex, "comando": comando, "riepilogo": output,
                "mossa": scelte.PROVVISTE_FINITE, "flusso": scelte.PROVVISTE_FINITE,
                "fase": "provviste_finite", "punti": costo, "scelte": [],
                "gruppo": gruppo, "ritorna": pending.get(nome),
            }
    return output


def esegui_comando(stato: dict, attore: str, testo: str, rng: Optional[random.Random] = None) -> str:
    pgmod.condividi_provviste(stato["personaggi"].values())
    scelta_iniziale = scelta_mossa_in_attesa(stato, attore) or tiro_in_attesa(stato, attore)
    prima = stato["personaggi"].get(attore, {}).get("indicatori", {}).get("supply")
    output = _esegui_con_slancio(stato, attore, testo, rng)
    pg = stato["personaggi"].get(attore)
    if not pg:
        return output
    comando = scelta_iniziale["comando"] if scelta_iniziale else testo
    output = _condividi_provviste(stato, pg, prima, comando, output)
    costo = pg.pop("costo_battuta_arresto", 0)
    if not costo or pg.get("morto"):
        return output
    pending = stato.setdefault("costo_pericolo_in_sospeso", {})
    precedente = pending.get(attore)
    riepilogo = f"{output}\nAffronta una Battuta d’Arresto. Compensa {costo} punti di Slancio."
    pending[attore] = {
        "id": uuid.uuid4().hex, "comando": comando,
        "riepilogo": riepilogo,
        "mossa": scelte.BATTUTA_ARRESTO, "flusso": scelte.BATTUTA_ARRESTO, "fase": "battuta_arresto",
        "punti": costo, "scelte": [], "ritorna": precedente,
        "gruppo": (precedente or scelta_iniziale or {}).get("gruppo"),
    }
    return riepilogo


def _esegui_con_slancio(stato, attore, testo, rng):
    """Conserva i dadi tra la raffica e l’eventuale scelta dello Slancio."""
    parti = shlex.split(testo.strip())
    cmd = canonico_comando(parti[0][1:]) if parti and parti[0].startswith("/") else ""
    pending = tiro_in_attesa(stato, attore)
    if cmd in ("slancio", "ritiroarciere"):
        if not pending:
            raise ValueError("Non hai un tiro in attesa di questa scelta.")
        atteso = comando_tiro_in_attesa(pending)
        if cmd != atteso:
            raise ValueError(f"Risolvi il tiro in sospeso con /{atteso}.")
        if len(parti) == 1:
            return pending["riepilogo"]
        if cmd == "ritiroarciere":
            if len(parti) != 3 or parti[1] not in "0 1 2 3 4 5 6 7".split() or parti[2] != pending["id"]:
                raise ValueError("Scelta non valida o tiro già risolto. Usa /ritiroarciere per controllare.")
            indici = mosse.dadi.indici_ritiro(int(parti[1]))
            valori = mosse.dadi.ritira_dadi_azione(pending["dadi"], indici, rng)
            replay = mosse.dadi.DadiConSlancio(rng, valori=valori, ritiro_deciso=True)
            return _risolvi_tiro(stato, attore, pending["comando"], replay)
        if (len(parti) not in (2, 3) or parti[1] not in ("brucia", "mantieni")
                or (len(parti) == 3 and parti[2] != pending["id"])):
            raise ValueError("Scelta non valida o tiro già risolto. Usa /slancio per controllare.")
        replay = mosse.dadi.DadiConSlancio(rng, parti[1], pending["dadi"], ritiro_deciso=True)
        risultato = _esegui_comando(stato, attore, pending["comando"], replay)
        stato["tiro_in_sospeso"].pop(attore)
        return risultato
    if cmd not in {"help", "aiuto", "scheda", "inventario", "zaino", "mosse", "tracce"}:
        if tiro := next((t for t in stato.get("tiro_in_sospeso", {}).values() if "comando" in t), None):
            raise ValueError(f"Risolvi il tiro in sospeso con /{comando_tiro_in_attesa(tiro)} prima di continuare.")
        if cmd not in COMANDI_SCELTA_MOSSA and stato.get("costo_pericolo_in_sospeso"):
            comando = comando_scelta_mossa(next(iter(stato["costo_pericolo_in_sospeso"].values())))
            raise ValueError(f"Risolvi la scelta della mossa con /{comando} prima di continuare.")
    if cmd in ("mossa", "giuramento", "danno", "stress", "esitogiuramento", *COMANDI_SCELTA_MOSSA):
        return _risolvi_tiro(stato, attore, testo, mosse.dadi.DadiConSlancio(rng))
    return _esegui_comando(stato, attore, testo, rng)


def _risolvi_tiro(stato, attore, testo, rng):
    tiri = stato.setdefault("tiro_in_sospeso", {})
    try:
        risultato = _esegui_comando(stato, attore, testo, rng)
    except mosse.dadi.RitiroRichiesto as exc:
        riepilogo = "Raffica di Arciere (−1 Provviste). Puoi ritirare qualsiasi dado una volta."
        tiri[attore] = {
            "id": uuid.uuid4().hex, "comando": testo, "fase": "ritiro_arciere",
            "dadi": list(exc.valori), "riepilogo": riepilogo,
        }
        return riepilogo
    except mosse.dadi.SlancioRichiesto as exc:
        e = exc.esito
        riepilogo = (
            f"Dado azione d6 {e.dado_azione} → punteggio {e.punteggio} contro dadi sfida "
            f"{e.sfida[0]} e {e.sfida[1]}: {e.descrizione}.\n"
            f"Bruciando lo Slancio ottieni: {mosse.dadi.NOMI_ESITO[e.esito_se_bruci]}.\n"
            "Scegli se bruciare lo Slancio o mantenere il risultato."
        )
        tiri[attore] = {
            "id": uuid.uuid4().hex, "comando": testo,
            "dadi": [e.dado_azione, *e.sfida], "riepilogo": riepilogo,
        }
        if rng.ritiro_deciso:
            tiri[attore]["fase"] = "slancio_arciere"
        return riepilogo
    tiri.pop(attore, None)
    return risultato


def _risolvi_costo_pericolo(stato, attore, pg, args, rng):
    pending = scelta_mossa_in_attesa(stato, attore)
    if not pending or comando_scelta_mossa(pending) != "costopericolo":
        raise ValueError("Non hai un costo di «Affronta un Pericolo» in sospeso.")
    if not args:
        return pending["riepilogo"] + "\n" + "\n".join(
            f"• {descrizione} (/costopericolo {scelta} {pending['id']})"
            for scelta, descrizione in COSTI_PERICOLO.items()
        )
    if len(args) != 2 or args[0] not in COSTI_PERICOLO or args[1] != pending["id"]:
        raise ValueError("Scelta non valida o già risolta. Usa /costopericolo per controllare.")
    scelta = args[0]
    if scelta in ("salute", "spirito"):
        aggiornato = deepcopy(pg)
        if scelta == "salute":
            risultato = mosse.risolvi_endure_harm(aggiornato, 1, rng=rng, rinvia_scelta=True)
        else:
            risultato = mosse.risolvi_resistenza_stress(aggiornato, 1, rng, rinvia_scelta=True)
        pg.update(aggiornato)
        _aggiorna_iniziativa(stato, attore, risultato)
        stato["registro"].append({"attore": attore, **risultato.per_registrazione()})
        risorsa = "health" if scelta == "salute" else "spirit"
        scelta_secondaria = scelte.apri(
            risultato, pending["comando"], f"{pending['riepilogo']}\nCosto scelto: {COSTI_PERICOLO[scelta]}.\n{_formatta(risultato)}",
            a_zero=pg["indicatori"][risorsa] == 0,
        )
        if scelta_secondaria:
            stato["costo_pericolo_in_sospeso"][attore] = scelta_secondaria
            return scelta_secondaria["riepilogo"]
        effetto = _formatta(risultato)
    elif scelta == "slancio":
        effetto = mosse.applica_effetto(pg, mosse.SLANCIO, -1)
    else:
        effetto = f"Provviste -1 → {pgmod.cambia_indicatore(pg, 'supply', -1)}"
    stato["costo_pericolo_in_sospeso"].pop(attore)
    return f"{pending['riepilogo']}\nCosto scelto: {COSTI_PERICOLO[scelta]}.\n{effetto}"


def _risolvi_scelta_combattimento(stato, attore, pg, args):
    pending = scelta_mossa_in_attesa(stato, attore)
    if not pending or comando_scelta_mossa(pending) != "sceltacombattimento":
        raise ValueError("Non hai una scelta di combattimento in sospeso.")
    if not args:
        return pending["riepilogo"]
    opzioni = opzioni_scelta_mossa(pending, pg)
    if len(args) != 2 or args[0] not in opzioni or args[1] != pending["id"]:
        raise ValueError("Scelta non valida o già risolta. Usa /sceltacombattimento per controllare.")
    scelta = args[0]
    esito = f"Scelta di combattimento: {opzioni[scelta]}."
    if pending["mossa"] == "combat/enter_the_fray":
        stato.setdefault("iniziativa", {})[attore] = "personaggio" if scelta == "iniziativa" else "nemico"
    if scelta == "slancio":
        bonus = 1 if pending["mossa"] == "combat/clash" else 2
        esito += f" Slancio {bonus:+d} → {pgmod.cambia_slancio(pg, bonus)}."
    elif scelta == "danno":
        esito += " Aggiungi 1 al danno inflitto al nemico con questa mossa."
    stato["costo_pericolo_in_sospeso"].pop(attore)
    return f"{pending['riepilogo']}\n{esito}"


def _risolvi_scelta_soggiorno(stato, attore, pg, args):
    pending = scelta_mossa_in_attesa(stato, attore)
    if not pending or pending.get("mossa") != SOGGIORNA:
        raise ValueError("Non hai una scelta di Soggiorna in sospeso.")
    if not args:
        return pending["riepilogo"]
    opzioni = opzioni_scelta_mossa(pending, pg)
    if len(args) != 2 or args[0] not in opzioni or args[1] != pending["id"]:
        raise ValueError("Scelta non valida o già risolta. Usa /sceltasoggiorno per controllare.")
    scelta = args[0]
    etichetta, indicatore, delta, condizione = SCELTE_SOGGIORNO[scelta]
    righe = [pending["riepilogo"], f"Scelta di Soggiorna: {etichetta}."]
    if condizione:
        pgmod.imposta_impatto(pg, condizione, False)
        righe.append(f"Debolezza rimossa: {pgmod.NOMI_IMPATTI[condizione]}.")
    if delta:
        righe.append(mosse.applica_effetto(pg, indicatore or mosse.SLANCIO, delta))
    else:
        righe.append("Chiedi di cosa ha bisogno la comunità. Un eventuale giuramento richiede una nuova mossa.")
    stato["costo_pericolo_in_sospeso"].pop(attore)
    return "\n".join(righe)


def _apri_scelta(stato, attore, risultato, comando, **contesto):
    testo = risultato.testo
    risultato.testo = ""
    scelta = scelte.apri(risultato, comando, _formatta(risultato), testo_esito=testo, **contesto)
    risultato.testo = testo
    if scelta:
        pending = stato.setdefault("costo_pericolo_in_sospeso", {})
        pending[attore] = scelta
        if scelta.pop("con_alleati", False) and scelta["fase"] == "benefici":
            scelta["gruppo"] = scelta["id"]
            scelta["riepilogo"] = f"{scelta['riepilogo']}\nOgni alleato conferma il proprio recupero."
            for nome, pg in stato["personaggi"].items():
                if nome != attore and not pg.get("morto"):
                    pending[nome] = {**scelta, "id": uuid.uuid4().hex, "scelte": []}
        return scelta["riepilogo"]
    return None


def _risolvi_scelta_mossa(stato, attore, pg, args, rng):
    pending = scelta_mossa_in_attesa(stato, attore)
    if not pending or not pending.get("flusso"):
        raise ValueError("Non hai una scelta della mossa in sospeso.")
    if not args:
        return pending["riepilogo"]
    if len(args) not in (2, 3) or args[1] != pending["id"]:
        raise ValueError("Scelta non valida o già risolta. Usa /sceltamossa per controllare.")
    opzioni = scelte.opzioni(stato, pg, pending)
    opzione = next((voce for voce in opzioni if voce.chiave == args[0]), None)
    if opzione is None:
        raise ValueError("Questa opzione non è disponibile.")
    testo = args[2].strip() if len(args) == 3 else ""
    if len(testo) > 280 or (testo and not opzione.campo):
        raise ValueError("Il testo della scelta non è valido.")
    if pending["fase"] == "gravita_prezzo":
        # Riusa il tiro completo, inclusi Slancio, registro e scelte a zero.
        costo = f"/{pending['costo_prezzo']} {opzione.chiave}"
        esito = _esegui_comando(stato, attore, costo, rng)
        output = f"{pending['riepilogo']}\n{esito}"
        successiva = scelta_mossa_in_attesa(stato, attore)
        if successiva is not pending:
            successiva.update(riepilogo=output, comando=pending["comando"], ritorna=pending.get("ritorna"))
            return output
        conclusa = True
    else:
        output, conclusa = scelte.risolvi(stato, pg, pending, opzione, testo, rng)
    if conclusa:
        if continuazione := pending.get("ritorna"):
            continuazione.update(id=uuid.uuid4().hex, riepilogo=output)
            stato["costo_pericolo_in_sospeso"][attore] = continuazione
            return output
        stato["costo_pericolo_in_sospeso"].pop(attore)
        if gruppo := pending.get("gruppo"):
            per_alleati = [altra for altra in stato["costo_pericolo_in_sospeso"].values()
                          if altra.get("gruppo") == gruppo]
            for altra in per_alleati:
                confermato = output.removeprefix(pending["riepilogo"]).strip()
                tipo = "Recupero" if pending["mossa"] in (SOGGIORNA, scelte.ACCAMPATI) else "Scelta"
                altra["riepilogo"] += f"\n{tipo} di {attore}: {confermato}"
    return output


def _esegui_comando(stato, attore, testo, rng):
    rng = rng or None
    parti = shlex.split(testo.strip())
    if not parti or not parti[0].startswith("/"):
        raise ValueError("Non è un comando.")
    cmd, args = canonico_comando(parti[0][1:]), parti[1:]
    pg = stato["personaggi"].get(attore)
    if pg is None:
        raise ValueError(f"Personaggio sconosciuto: {attore}")
    try:
        if cmd == "costopericolo":
            return _risolvi_costo_pericolo(stato, attore, pg, args, rng)
        if cmd == "sceltacombattimento":
            return _risolvi_scelta_combattimento(stato, attore, pg, args)
        if cmd == "sceltasoggiorno":
            if (scelta_mossa_in_attesa(stato, attore) or {}).get("flusso") == SOGGIORNA:
                return _risolvi_scelta_mossa(stato, attore, pg, args, rng)
            return _risolvi_scelta_soggiorno(stato, attore, pg, args)
        if cmd == "sceltamossa":
            return _risolvi_scelta_mossa(stato, attore, pg, args, rng)
        if cmd == "prezzo":
            if args:
                raise ValueError("Uso: /prezzo")
            pending = {
                "id": uuid.uuid4().hex, "comando": testo, "riepilogo": "Paga il Prezzo. Scegli come risolvere il costo.",
                "mossa": "fate/pay_the_price", "flusso": "fate/pay_the_price", "fase": "prezzo", "scelte": [],
            }
            stato.setdefault("costo_pericolo_in_sospeso", {})[attore] = pending
            return pending["riepilogo"]
        if cmd in ("help", "aiuto"):
            return AIUTO
        if cmd == "scheda":
            return "\n\n".join(filter(None, (pgmod.riepilogo(pg), pgmod.testo_abilita_sbloccate(pg))))
        if cmd in ("inventario", "zaino"):
            if args:
                raise ValueError(f"Usa /{cmd} oppure Nome: /{cmd}.")
            inventario = pg.get("inventario", [])
            contenuto = "\n".join(f"• {oggetto}" for oggetto in inventario) or "Inventario vuoto."
            return f"Inventario — {attore}\n{contenuto}"
        if cmd == "mosse":
            return mosse.elenca_mosse_testo()
        if cmd == "morte":
            risultato = mosse.muori(pg)
            stato["registro"].append(
                {"attore": attore, **risultato.per_registrazione()}
            )
            return _formatta(risultato)
        if cmd in ("danno", "stress"):
            if not args or not args[0].isdigit():
                raise ValueError(f"Uso: /{cmd} <n>")
            if cmd == "stress" and len(args) != 1:
                raise ValueError("Uso: /stress <n>")
            scelta_forte, su_zero = "slancio", "ferito"
            for a in (x.lower() for x in args[1:]):
                if a in ("salute", "slancio"):
                    scelta_forte = a
                elif a in ("ferito", "mutilato", "tabella"):
                    su_zero = a
                else:
                    raise ValueError(f"Opzione sconosciuta: {a}")
            aggiornato = deepcopy(pg)
            id_mossa = mosse.SOPPORTA_DANNO if cmd == "danno" else scelte.STRESS
            bonus = scelte.bonus_mossa(stato, pg, id_mossa)
            if cmd == "stress":
                risultato = mosse.risolvi_resistenza_stress(aggiornato, int(args[0]), rng, rinvia_scelta=True, bonus=bonus)
            else:
                risultato = mosse.risolvi_endure_harm(
                    aggiornato, int(args[0]), scelta_forte, su_zero, rng, rinvia_scelta=len(args) == 1, bonus=bonus,
                )
            scelte.consuma_bonus(stato, pg, id_mossa)
            pg.update(aggiornato)
            _aggiorna_iniziativa(stato, attore, risultato)
            stato["registro"].append({"attore": attore, **risultato.per_registrazione()})
            if len(args) == 1:
                risorsa = "health" if cmd == "danno" else "spirit"
                output = _apri_scelta(stato, attore, risultato, testo, a_zero=pg["indicatori"][risorsa] == 0)
                if output:
                    return output
            return _formatta(risultato)
        if cmd == "mossa":
            felino = any(arg.casefold() == "felino" for arg in args)
            caccia = any(arg.casefold() == "cacciando" for arg in args)
            arciere = any(arg.casefold() == "arciere" for arg in args)
            arco = any(arg.casefold() == "arco" for arg in args)
            fabbrica_frecce = any(arg.casefold() == "fabbrica-frecce" for arg in args)
            legame = "con-legame" in args
            con_alleati = "con-alleati" in args
            destinatari = [arg[3:] for arg in args if arg.startswith("su=")]
            nome, scelta, bonus, brucia = _parse_mossa([
                arg for arg in args if arg.casefold() not in ("felino", "arciere", "arco", "cacciando", "fabbrica-frecce")
                and arg not in ("con-legame", "con-alleati")
                and not arg.startswith("su=")
            ])
            if brucia:
                raise ValueError("Tira la mossa e scegli dopo con /slancio brucia.")
            mossa, _ = dati.trova_mossa(nome)
            if fabbrica_frecce and (mossa != scelte.FABBRICA_FRECCE
                                    or not pgmod.abilita_attiva(pg, "combat_talent/fletcher", 0)):
                raise ValueError("Fabbricare frecce di qualità richiede Fabbricante di frecce e Procurati un Vantaggio.")
            if mossa == scelte.GIURAMENTO:
                raise ValueError("Per iniziare un giuramento con una traccia usa /giuramento <grado> <testo>.")
            if mossa == scelte.STRESS:
                raise ValueError("Per Sopporta lo Stress usa /stress <punti>, così il motore può aggiornare lo Spirito.")
            if con_alleati and mossa not in (SOGGIORNA, scelte.ACCAMPATI):
                raise ValueError("L’opzione con-alleati si usa con Soggiorna o Accampati.")
            if legame and mossa not in (SOGGIORNA, scelte.VIAGGIO):
                raise ValueError("Usa con-legame con Soggiorna o alla partenza di un viaggio.")
            iniziativa = stato.get("iniziativa", {}).get(attore)
            if mossa == "combat/strike" and iniziativa == "nemico":
                raise ValueError("Il nemico ha l’iniziativa. Usa Scontrati.")
            if mossa == "combat/clash" and iniziativa == "personaggio":
                raise ValueError("Hai l’iniziativa. Usa Colpisci.")
            if mossa in mosse.MOSSE_ATTACCO_CON_ARCO and iniziativa == "fuori":
                raise ValueError("Prima di attaccare usa Entra nella Mischia.")
            if destinatari and (mossa != scelte.GUARISCI or len(destinatari) != 1):
                raise ValueError('Usa "su=Nome del personaggio" solo con Guarisci.')
            destinatario = pg
            if mossa == scelte.GUARISCI:
                destinatario = next((p for p in stato["personaggi"].values()
                                     if p["nome"].casefold() == destinatari[0].casefold()), None) if destinatari else pg
                if not destinatario or destinatario.get("morto"):
                    raise ValueError("Scegli un personaggio vivo da curare.")
                scelta = min(("wits", "iron"), key=pg["statistiche"].get) if destinatario is pg else "wits"
            bonus += int(legame) + int(fabbrica_frecce) + scelte.bonus_mossa(stato, pg, mossa)
            raffiche = stato.setdefault("raffiche_arciere", {})
            if arciere and raffiche.get(attore):
                raise ValueError("Hai già usato la raffica di Arciere in questo scontro.")
            risultato = mosse.risolvi_azione(pg, mossa, scelta, bonus, rng=rng, felino=felino, arciere=arciere, arco=arco, caccia=caccia)
            _aggiorna_iniziativa(stato, attore, risultato)
            if fabbrica_frecce:
                risultato.note.append("Fabbrichi frecce di qualità.")
            if arciere:
                raffiche[attore] = True
            elif mossa == "combat/enter_the_fray":
                raffiche.pop(attore, None)
            scelte.consuma_bonus(stato, pg, mossa)
            if mossa in scelte.CONSEGUENZE and risultato.esito["esito"] == mosse.dadi.FALLIMENTO:
                risultato.effetti.extend(mosse.muori(pg).effetti)
            stato["registro"].append(
                {"attore": attore, **risultato.per_registrazione()}
            )
            esito = risultato.esito["esito"]
            scelta_combattimento = (risultato.mossa, esito) in (
                ("combat/clash", mosse.dadi.COLPO_FORTE), ("combat/enter_the_fray", mosse.dadi.COLPO_DEBOLE),
            )
            if scelta_combattimento:
                risultato.testo = ("Infliggi il tuo danno e ottieni l’iniziativa."
                                   if risultato.mossa == "combat/clash" else "")
            output = _formatta(risultato)
            if scelta_combattimento or (
                risultato.mossa == mosse.AFFRONTARE_PERICOLO and esito == mosse.dadi.COLPO_DEBOLE
            ):
                stato.setdefault("costo_pericolo_in_sospeso", {})[attore] = {
                    "id": uuid.uuid4().hex, "comando": testo, "riepilogo": output, "mossa": risultato.mossa,
                }
            else:
                output = _apri_scelta(stato, attore, risultato, testo, legame=legame, con_alleati=con_alleati,
                                      destinatario=destinatario["nome"], legami=bool(pg.get("legami")),
                                      fabbrica_frecce=fabbrica_frecce) or output
            return output
        if cmd == "oracolo":
            if not args:
                raise ValueError("Indica la tabella, es. /oracolo action")
            r = oracoli.tira_oracolo(" ".join(args), rng)
            return f"{r['nome']} (d100 = {r['tiro']}): {r['testo']}"
        if cmd == "si":
            r = oracoli.chiedi_oracolo(args[0] if args else "50/50", rng)
            extra = " — eccezione: qualcosa di inatteso" if r["coincidenza"] else ""
            return f"d100 = {r['tiro']} (soglia {r['soglia']}): {'SÌ' if r['si'] else 'NO'}{extra}"
        if cmd == "giuramento":
            if len(args) < 2:
                raise ValueError("Uso: /giuramento <grado> <testo>")

            rango = tracce.normalizza_rango(args[0])
            testo = " ".join(args[1:]).strip()
            nomi_grado = {rango} | {nome for nome, chiave in tracce.ALIAS_RANGHI.items() if chiave == rango}
            chiavi = {f"{attore.casefold()}|{nome}|{testo.casefold()}" for nome in nomi_grado}

            esistente = next(
                (t for t in stato["tracce"] if t.get("chiave_voto") in chiavi),
                None,
            )

            if esistente is not None:
                return (
                    "Giuramento già fatto. La traccia esiste già.\n"
                    f"{tracce.descrivi(esistente, mostra_id=False)}"
                )

            t = tracce.nuova_traccia("voto", testo, rango, attore)
            t["chiave_voto"] = f"{attore.casefold()}|{rango}|{testo.casefold()}"
            risultato = mosse.risolvi_azione(
                pg,
                "swear_an_iron_vow",
                None,
                scelte.bonus_mossa(stato, pg, scelte.GIURAMENTO),
                False,
                rng,
            )
            scelte.consuma_bonus(stato, pg, scelte.GIURAMENTO)
            stato["tracce"].append(t)
            if output := _apri_scelta(stato, attore, risultato, shlex.join(parti), traccia=t["id"]):
                return output
            return f"Giuramento di ferro: {tracce.descrivi(t, mostra_id=False)}\n" + _formatta(risultato)
        if cmd == "traccia":
            if len(args) < 3:
                raise ValueError("Uso: /traccia <tipo> <grado> <nome>")
            nome = " ".join(args[2:])
            if any(word.startswith("/") for word in nome.split()):
                raise ValueError("Invia un comando alla volta. Dopo aver creato la traccia puoi segnare il progresso dal risultato.")
            t = tracce.nuova_traccia(args[0].lower(), nome, args[1], attore)
            stato["tracce"].append(t)
            return f"Traccia creata: {tracce.descrivi(t, mostra_id=False)}"
        if cmd == "tracce":
            return "\n".join(tracce.descrivi(t) for t in stato["tracce"]) or "Nessuna traccia."
        if cmd == "segna":
            if not args:
                raise ValueError("Uso: /segna <traccia> [n]")
            t = tracce.trova_traccia(stato["tracce"], args[0])
            if t is None:
                raise ValueError("Traccia non trovata o ambigua.")
            if voto_in_attesa(t) or t.get("completata"):
                raise ValueError("Questa traccia non può ricevere progresso.")
            volte = int(args[1]) if len(args) > 1 and args[1].isdigit() else 1
            tracce.segna_progresso(t, volte)
            return f"Progresso registrato: {tracce.descrivi(t, mostra_id=False)}"
        if cmd == "esitogiuramento":
            if len(args) not in (2, 3) or args[1] not in ("rinnova", "rinuncia"):
                raise ValueError("Uso: /esitogiuramento <traccia> rinnova|rinuncia")
            t = tracce.trova_traccia(stato["tracce"], args[0])
            if not t or not voto_in_attesa(t) or (len(args) == 3 and args[2] != t.get("evento_completamento")):
                raise ValueError("Non c'è un fallimento in attesa di una scelta per questo giuramento.")
            if t.get("proprietario") and t["proprietario"] != attore:
                raise ValueError("Seleziona il personaggio che ha fatto il giuramento.")
            if args[1] == "rinnova":
                t["decisione_fallimento"] = "rinnova"
                t["completata"] = False
                ranghi = list(tracce.RANGHI)
                t["rango"] = ranghi[min(ranghi.index(t["rango"]) + 1, len(ranghi) - 1)]
                t["tacche"] = min(4, t["tacche"])
                return f"Giuramento rinnovato: {tracce.descrivi(t, mostra_id=False)}"
            stress = list(tracce.RANGHI).index(t["rango"]) + 1
            risultato = scelte.subisci(pg, "stress", str(stress), rng)
            t["decisione_fallimento"] = "rinuncia"
            t["completata"] = True
            risultato.note.insert(0, f"Giuramento abbandonato: {t['nome']}.")
            return _apri_scelta(stato, attore, risultato, testo, a_zero=pg["indicatori"]["spirit"] == 0) or _formatta(risultato)
        if cmd == "completa":
            if not args:
                raise ValueError("Uso: /completa <traccia> [mossa]")

            t = tracce.trova_traccia(stato["tracce"], args[0])
            if t is None:
                raise ValueError("Traccia non trovata o ambigua.")

            if voto_in_attesa(t):
                return "Il tiro per il giuramento è già fallito. Scegli se rinnovare l'impegno o rinunciare."
            if t.get("completata"):
                return (
                    "Questa traccia è già stata completata; "
                    "nessuna nuova ricompensa è stata registrata.\n"
                    f"{tracce.descrivi(t, mostra_id=False)}"
                )

            predefinita = tracce.MOSSE_CHIUSURA.get(t["tipo"])
            if not predefinita and len(args) == 1:
                raise ValueError("Indica la mossa di progresso per questa traccia.")

            if t["tipo"] == "combattimento" and not puo_finire_lotta(stato, attore):
                raise ValueError("Per Finire la Lotta devi aver ottenuto un successo forte nella mossa precedente.")
            risultato = mosse.risolvi_progresso(
                pg,
                t,
                args[1] if len(args) > 1 else predefinita,
                rng,
            )
            if risultato.mossa == scelte.LOTTA:
                _aggiorna_iniziativa(stato, attore, risultato)
            if t.get("fardello") and risultato.esito["esito"] == mosse.dadi.COLPO_FORTE:
                impatto = t["fardello"]
                pgmod.imposta_impatto(pg, impatto, False)
                risultato.effetti.append(f"Fardello rimosso: {pgmod.NOMI_IMPATTI[impatto]}.")

            t.pop("decisione_fallimento", None)
            fallimento_voto = (t["tipo"] == "voto" and risultato.mossa == "quest/fulfill_your_vow"
                               and risultato.esito["esito"] == mosse.dadi.FALLIMENTO)
            t["completata"] = not fallimento_voto
            t["evento_completamento"] = uuid.uuid4().hex
            t["esito_completamento"] = risultato.per_registrazione()
            stato["registro"].append(
                {"attore": attore, **risultato.per_registrazione()}
            )
            output = _formatta(risultato)
            if fallimento_voto:
                output += "\nScegli se rinnovare l'impegno o rinunciare al giuramento."
            elif scelta_output := _apri_scelta(stato, attore, risultato, testo, traccia=t["id"]):
                if risultato.mossa in (scelte.LOTTA, scelte.DESTINAZIONE) and risultato.esito["esito"] != mosse.dadi.COLPO_FORTE:
                    t["completata"] = False
                return scelta_output
            return output
    except KeyError as e:
        raise ValueError(str(e.args[0])) from e
    if cmd == "allevia":
        raise ValueError("Per recuperare Spirito in una comunità usa /mossa Soggiorna cuore e scegli Socializzare.")
    raise ValueError(f"Comando sconosciuto: /{cmd}. Usa /help.")

def prompt_dm(stato: dict) -> str:
    vivi = [pg for pg in stato["personaggi"].values() if not pg.get("morto")]
    morti = [pg["nome"] for pg in stato["personaggi"].values() if pg.get("morto")]
    schede = "\n".join(pgmod.riepilogo(pg) for pg in vivi) or "(nessun personaggio vivo)"
    cimitero = ", ".join(morti) or "(nessuno)"
    voci = "\n".join(tracce.descrivi(t) for t in stato["tracce"]) or "(nessuna traccia)"
    return (
        # ... testo esistente ...
        f"PERSONAGGI VIVI:\n{schede}\n\nPERSONAGGI MORTI (nel cimitero, non possono agire né parlare): {cimitero}\n\n"
        f"TRACCE:\n{voci}\n"
    )
