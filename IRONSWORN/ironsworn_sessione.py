"""Sessione Ironsworn: stato serializzabile, comandi testuali e istruzioni per il DM AI."""

from __future__ import annotations

import random
import shlex
import uuid
from typing import Optional

from IRONSWORN import ironsworn_dati as dati
from IRONSWORN import ironsworn_mosse as mosse
from IRONSWORN import ironsworn_oracoli as oracoli
from IRONSWORN import ironsworn_personaggio as pgmod
from IRONSWORN import ironsworn_tracce as tracce

AIUTO = (
    "Comandi Ironsworn:\n"
    "/scheda — mostra la scheda\n"
    "/inventario o /zaino — mostra l'equipaggiamento del personaggio selezionato\n"
    "/modalita interattiva|classica — nella web app, scegli i tiri manuali o automatici\n"
    "/mosse — elenca le mosse\n"
    "/morte — segna il personaggio come morto e lo manda nel cimitero\n"
    "/danno <n> [salute|slancio] [ferito|mutilato|tabella] — subisci danno fisico (Endure Harm)\n"
    "/mossa <nome> [statistica] [+bonus] [brucia] — tira una mossa con tiro azione\n"
    "/oracolo <tabella> — tira su una tabella (es. action, theme, pay_the_price)\n"
    "/si <probabilita> — domanda sì/no (quasi_certo, probabile, 50/50, improbabile, poco_probabile)\n"
    "/voto <rango> <testo> — giura un voto (problematico, pericoloso, formidabile, estremo, epico)\n"
    "/traccia <tipo> <rango> <nome> — crea una traccia (viaggio, combattimento, legame, altro)\n"
    "/tracce — elenca le tracce\n"
    "/segna <traccia> [n] — segna progresso\n"
    "/completa <traccia> [mossa] — tiro progresso (default: fulfill_your_vow)"
)


def nuovo_stato() -> dict:
    return {
        "personaggi": {},
        "tracce": [],
        "registro": [],
        "tiro_in_sospeso": {},
    }


def aggiungi_personaggio(stato: dict, pg: dict) -> None:
    if pg["nome"] in stato["personaggi"]:
        raise ValueError("Esiste già un personaggio con questo nome.")
    stato["personaggi"][pg["nome"]] = pg


def _formatta(r: mosse.RisultatoMossa) -> str:
    e = r.esito
    righe = [f"{r.nome}: {' '.join(r.note)}"]
    if e:
        dado = f"d6 {e['dado_azione']} → " if e["dado_azione"] is not None else ""
        righe.append(
            f"{dado}punteggio {e['punteggio']} vs {e['sfida'][0]} e {e['sfida'][1]}: "
            f"{mosse.dadi.NOMI_ESITO[e['esito']]}{' (coincidenza)' if e['coincidenza'] else ''}"
        )
    if r.bruciabile:
        righe.append("Puoi bruciare lo slancio per migliorare l'esito (ripeti con 'brucia').")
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
        elif b[0] in "+-" and b[1:].isdigit():
            bonus += int(b)
        elif b in dati.STATISTICHE or b in pgmod.INDICATORI:
            scelta = b
        else:
            nome.append(a)
    return " ".join(nome), scelta, bonus, brucia


def esegui_comando(stato: dict, attore: str, testo: str, rng: Optional[random.Random] = None) -> str:
    """Interpreta un comando /... e restituisce il testo da mostrare. Solleva ValueError su input errato."""
    rng = rng or None
    parti = shlex.split(testo.strip())
    if not parti or not parti[0].startswith("/"):
        raise ValueError("Non è un comando.")
    cmd, args = parti[0][1:].lower(), parti[1:]
    pg = stato["personaggi"].get(attore)
    if pg is None:
        raise ValueError(f"Personaggio sconosciuto: {attore}")
    try:
        if cmd in ("help", "aiuto"):
            return AIUTO
        if cmd == "scheda":
            return pgmod.riepilogo(pg)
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
        if cmd == "danno":
            if not args or not args[0].isdigit():
                raise ValueError("Uso: /danno <n> [salute|slancio] [ferito|mutilato|tabella]")
            scelta_forte, su_zero = "slancio", "ferito"
            for a in (x.lower() for x in args[1:]):
                if a in ("salute", "slancio"):
                    scelta_forte = a
                elif a in ("ferito", "mutilato", "tabella"):
                    su_zero = a
                else:
                    raise ValueError(f"Opzione sconosciuta: {a}")
            risultato = mosse.risolvi_endure_harm(pg, int(args[0]), scelta_forte, su_zero, rng)
            stato["registro"].append({"attore": attore, **risultato.per_registrazione()})
            return _formatta(risultato)
        if cmd == "mossa":
            nome, scelta, bonus, brucia = _parse_mossa(args)
            pending = stato.get("tiro_in_sospeso", {}).get(attore)

            if brucia and pending:
                risultato = mosse.applica_bruciatura(pg, pending)
                stato.setdefault("tiro_in_sospeso", {}).pop(attore, None)
                stato["registro"].append(
                    {"attore": attore, **risultato.per_registrazione()}
                )
                return _formatta(risultato)

            risultato = mosse.risolvi_azione(pg, nome, scelta, bonus, brucia, rng)

            if risultato.bruciabile:
                stato.setdefault("tiro_in_sospeso", {})[attore] = risultato.per_registrazione()

            stato["registro"].append(
                {"attore": attore, **risultato.per_registrazione()}
            )
            return _formatta(risultato)
        if cmd == "oracolo":
            if not args:
                raise ValueError("Indica la tabella, es. /oracolo action")
            r = oracoli.tira_oracolo(args[0], rng)
            return f"{r['nome']} (d100 = {r['tiro']}): {r['testo']}"
        if cmd == "si":
            r = oracoli.chiedi_oracolo(args[0] if args else "50/50", rng)
            extra = " — eccezione: qualcosa di inatteso" if r["coincidenza"] else ""
            return f"d100 = {r['tiro']} (soglia {r['soglia']}): {'SÌ' if r['si'] else 'NO'}{extra}"
        if cmd == "voto":
            if len(args) < 2:
                raise ValueError("Uso: /voto <rango> <testo>")

            rango = args[0]
            testo = " ".join(args[1:])
            chiave = f"{attore.casefold()}|{rango.casefold()}|{testo.strip().casefold()}"

            esistente = next(
                (t for t in stato["tracce"] if t.get("chiave_voto") == chiave),
                None,
            )

            if esistente is not None:
                return (
                    "Voto già giurato; nessuna traccia duplicata è stata creata.\n"
                    f"{tracce.descrivi(esistente)}"
                )

            t = tracce.nuova_traccia("voto", testo, rango, attore)
            t["chiave_voto"] = chiave
            stato["tracce"].append(t)

            risultato = mosse.risolvi_azione(
                pg,
                "swear_an_iron_vow",
                None,
                0,
                False,
                rng,
            )
            return f"Voto giurato: {tracce.descrivi(t)}\n" + _formatta(risultato)
        if cmd == "traccia":
            if len(args) < 3:
                raise ValueError("Uso: /traccia <tipo> <rango> <nome>")
            nome = " ".join(args[2:])
            if any(word.startswith("/") for word in nome.split()):
                raise ValueError("Invia un comando alla volta. Dopo aver creato la traccia puoi segnare il progresso dal risultato.")
            t = tracce.nuova_traccia(args[0].lower(), nome, args[1], attore)
            stato["tracce"].append(t)
            return f"Traccia creata: {tracce.descrivi(t)}"
        if cmd == "tracce":
            return "\n".join(tracce.descrivi(t) for t in stato["tracce"]) or "Nessuna traccia."
        if cmd == "segna":
            if not args:
                raise ValueError("Uso: /segna <traccia> [n]")
            t = tracce.trova_traccia(stato["tracce"], args[0])
            if t is None:
                raise ValueError("Traccia non trovata o ambigua.")
            volte = int(args[1]) if len(args) > 1 and args[1].isdigit() else 1
            tracce.segna_progresso(t, volte)
            return tracce.descrivi(t)
        if cmd == "completa":
            if not args:
                raise ValueError("Uso: /completa <traccia> [mossa]")

            t = tracce.trova_traccia(stato["tracce"], args[0])
            if t is None:
                raise ValueError("Traccia non trovata o ambigua.")

            if t.get("completata"):
                return (
                    "Questa traccia è già stata completata; "
                    "nessuna nuova ricompensa è stata registrata.\n"
                    f"{tracce.descrivi(t)}"
                )

            predefinita = {
                "viaggio": "reach_your_destination",
                "combattimento": "end_the_fight",
            }.get(t["tipo"], "fulfill_your_vow")

            risultato = mosse.risolvi_progresso(
                pg,
                t,
                args[1] if len(args) > 1 else predefinita,
                rng,
            )

            t["completata"] = True
            t["evento_completamento"] = uuid.uuid4().hex
            t["esito_completamento"] = risultato.per_registrazione()
            stato["registro"].append(
                {"attore": attore, **risultato.per_registrazione()}
            )
            return _formatta(risultato)
    except KeyError as e:
        raise ValueError(str(e.args[0])) from e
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
