"""Motore di sessione condiviso per un DM AI non proattivo.

Il modulo coordina stato di scena, personaggio attivo, azioni del giocatore
e risposte del Dungeon Master AI. È pensato per essere importato sia da
`dnd_web.py` sia, in futuro, da `dnd_fork.py`.
"""

from __future__ import annotations

from typing import Any

import ai_gate
import character_state
import rpg_core


AZIONI_SEMPRE_DISPONIBILI = {
    "attendi",
    "esamina",
    "parla",
    "inventario",
    "stato",
    "aiuto",
}

AZIONI_CONDIZIONALI = {
    "avanza": lambda sessione: sessione["scena"].get("esplorazione_attiva", False),
    "attacca": lambda sessione: sessione["scena"].get("combattimento_attivo", False),
    "difendi": lambda sessione: sessione["scena"].get("combattimento_attivo", False),
    "lancia_incantesimo": lambda sessione: bool(
        sessione["personaggio"].get("incantesimi_memorizzati")
    ),
    "usa_oggetto": lambda sessione: bool(
        sessione["personaggio"].get("equip")
    ),
}

CAMPI_STATO_AUTORIZZATI = {
    "luogo",
    "illuminazione",
    "mostri_presenti",
    "mostri_rilevati",
    "incontro_attivo",
    "incontro_possibile",
    "combattimento_attivo",
    "esplorazione_attiva",
    "morale_applicabile",
    "reazione_gia_risolta",
    "incantesimo_selezionato",
    "azioni_pendenti",
    "ultimo_evento",
}


def nuova_sessione(
    personaggio: dict[str, Any],
    scena: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Crea una sessione con personaggio attivo e stato di scena."""
    return {
        "personaggio": dict(personaggio or {}),
        "scena": ai_gate.nuova_scena(**(scena or {})),
        "turno": 0,
        "ultimo_azione": "",
        "storia": [],
    }


def meccaniche_disponibili(sessione: dict[str, Any]) -> list[str]:
    """Restituisce le meccaniche BECMI autorizzate nella scena corrente."""
    return [
        tipo
        for tipo in ai_gate.MECCANICHE_BECMI
        if ai_gate.abilita_meccanica(tipo, sessione["scena"])
    ]


def opzioni_disponibili(sessione: dict[str, Any]) -> list[str]:
    """Restituisce le azioni che il giocatore può dichiarare nel turno."""
    opzioni = list(AZIONI_SEMPRE_DISPONIBILI)

    for azione, condizione in AZIONI_CONDIZIONALI.items():
        if condizione(sessione):
            opzioni.append(azione)

    return sorted(opzioni)


def valida_azione(azione: str, sessione: dict[str, Any]) -> tuple[bool, str]:
    """Verifica che l'azione dichiarata dal giocatore sia disponibile."""
    azione_normale = (azione or "").strip().lower()

    if not azione_normale:
        return False, "Dichiara un'azione prima di procedere."

    if azione_normale in AZIONI_SEMPRE_DISPONIBILI:
        return True, ""

    condizione = AZIONI_CONDIZIONALI.get(azione_normale)

    if condizione and condizione(sessione):
        return True, ""

    disponibili = ", ".join(opzioni_disponibili(sessione))
    return False, (
        f"L'azione '{azione_normale}' non è disponibile nella situazione attuale. "
        f"Azioni disponibili: {disponibili}."
    )


def applica_azione(
    sessione: dict[str, Any],
    azione: str,
) -> tuple[bool, str]:
    """Applica un'azione del giocatore solo se valida; non esegue tiri."""
    valida, errore = valida_azione(azione, sessione)

    if not valida:
        return False, errore

    azione_normale = azione.strip().lower()
    sessione["ultimo_azione"] = azione_normale
    sessione["turno"] += 1
    sessione["scena"]["azioni_pendenti"] = []

    if azione_normale == "avanza":
        sessione["scena"]["ultimo_evento"] = "avanzamento"
    elif azione_normale == "attacca":
        sessione["scena"]["ultimo_evento"] = "attacco_dichiarato"
    elif azione_normale == "lancia_incantesimo":
        sessione["scena"]["ultimo_evento"] = "incantesimo_dichiarato"
    else:
        sessione["scena"]["ultimo_evento"] = azione_normale

    return True, ""


def elabora_risposta_ai(
    sessione: dict[str, Any],
    risposta: Any,
) -> tuple[dict[str, Any] | None, list[dict[str, Any]], str]:
    """Valida la risposta AI, filtra le meccaniche e aggiorna solo lo stato consentito."""
    risposta_valida, errore = rpg_core.valida_risposta_ai(risposta)

    if risposta_valida is None:
        return None, [], errore

    meccaniche_valide, meccaniche_rifiutate = ai_gate.filtra_meccaniche(
        risposta_valida["meccaniche_richieste"],
        sessione["scena"],
    )

    risposta_valida["meccaniche_richieste"] = meccaniche_valide

    aggiornamenti = risposta_valida.get("aggiornamenti_stato") or {}
    aggiornamenti_applicati = {
        campo: valore
        for campo, valore in aggiornamenti.items()
        if campo in CAMPI_STATO_AUTORIZZATI
    }

    sessione["scena"].update(aggiornamenti_applicati)
    sessione["storia"].append(
        {
            "ruolo": "dm",
            "narrazione": risposta_valida["narrazione"],
            "turno": sessione["turno"],
        }
    )

    return risposta_valida, meccaniche_rifiutate, ""


def riepilogo_sessione(sessione: dict[str, Any]) -> dict[str, Any]:
    """Restituisce lo stato sicuro per UI, comandi e prompt successivi."""
    return {
        "personaggio": character_state.stato_personaggio(sessione["personaggio"]),
        "scena": dict(sessione["scena"]),
        "turno": sessione["turno"],
        "ultimo_azione": sessione["ultimo_azione"],
        "meccaniche_disponibili": meccaniche_disponibili(sessione),
        "opzioni_disponibili": opzioni_disponibili(sessione),
    }
