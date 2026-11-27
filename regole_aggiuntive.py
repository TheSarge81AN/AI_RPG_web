"""Catalogo delle regole aggiuntive selezionabili per avventura.

Le regole D&D 5e sono risolte dal motore deterministico in `motore_regole.py`.
Le regole Basic Fantasy RPG sono adattamenti homebrew e restano delegate al DM AI
finché non viene integrata una risoluzione deterministica dedicata.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RegolaAggiuntiva:
    id: str
    titolo: str
    descrizione: str
    istruzione_dm: str
    compatibilita: str = "D&D 5e"
    implementazione: str = "deterministica"
    motore: str = ""

    def per_interfaccia(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "titolo": self.titolo,
            "descrizione": self.descrizione,
            "compatibilita": self.compatibilita,
            "implementazione": self.implementazione,
        }


class CatalogoRegoleAggiuntive:
    FONTE_5E = "D&D 5e Basic Rules e SRD 5.2.1 (CC BY 4.0)"
    URL_5E = "https://media.wizards.com/2018/dnd/downloads/DnD_BasicRules_2018.pdf"
    URL_SRD = "https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf"

    FONTE_BASIC_FANTASY = "Basic Fantasy RPG, di Chris Gonnerman e collaboratori (CC BY-SA 4.0)"
    URL_BASIC_FANTASY = "https://www.basicfantasy.org/downloads.html"
    URL_LICENZA_BASIC_FANTASY = "https://creativecommons.org/licenses/by-sa/4.0/"

    REGOLE = (
        RegolaAggiuntiva(
            id="iniziativa_5e",
            titolo="Iniziativa D&D 5e",
            descrizione="Ordina i combattenti con d20 più modificatore di iniziativa.",
            istruzione_dm=(
                "Usa l'esito dell'iniziativa calcolato dal motore deterministico. "
                "Non ricalcolare i tiri: narra soltanto l'ordine dei turni e le conseguenze."
            ),
            motore="iniziativa_5e",
        ),
        RegolaAggiuntiva(
            id="attacco_danno_5e",
            titolo="Attacco e danno D&D 5e",
            descrizione="Risolve tiro per colpire, colpi critici e danni con resistenze.",
            istruzione_dm=(
                "Usa gli esiti di attacco e danno prodotti dal motore deterministico. "
                "Descrivi l'esito senza alterare il risultato meccanico."
            ),
            motore="attacco_5e,danno_5e",
        ),
        RegolaAggiuntiva(
            id="salvezze_abilita_5e",
            titolo="Tiri salvezza e prove di abilità D&D 5e",
            descrizione="Risolve salvezze e abilità con d20, modificatori e CD.",
            istruzione_dm=(
                "Usa l'esito deterministico per salvezze e prove di abilità. "
                "Non sostituire il risultato con una valutazione narrativa."
            ),
            motore="salvezza_5e,prova_abilita_5e",
        ),
        RegolaAggiuntiva(
            id="morte_5e",
            titolo="Tiri salvezza contro morte D&D 5e",
            descrizione="Gestisce stabilizzazione, morte e rialzo a 1 PF.",
            istruzione_dm=(
                "Usa lo stato dei tiri salvezza contro morte calcolato dal motore. "
                "Applica stabilizzazione, morte o rialzo solo quando l'esito lo indica."
            ),
            motore="StatoTiriSalvezzaMorte",
        ),
        RegolaAggiuntiva(
            id="condizioni_5e",
            titolo="Condizioni di stato D&D 5e",
            descrizione="Applica e rimuove condizioni standard con effetti tracciabili.",
            istruzione_dm=(
                "Applica o rimuove le condizioni solo attraverso il motore deterministico. "
                "Descrivi gli effetti narrativi senza modificare lo stato meccanico."
            ),
            motore="applica_condizione,rimuovi_condizione",
        ),
        RegolaAggiuntiva(
            id="riposo_5e",
            titolo="Riposo breve e lungo D&D 5e",
            descrizione="Gestisce recupero PF, dadi vita e slot incantesimo.",
            istruzione_dm=(
                "Usa gli esiti di riposo breve e lungo calcolati dal motore. "
                "Non recuperare PF, dadi vita o slot oltre al risultato calcolato."
            ),
            motore="riposo_breve,riposo_lungo",
        ),
        RegolaAggiuntiva(
            id="sorpresa_iniziativa",
            titolo="Sorpresa e iniziativa Basic Fantasy",
            descrizione="Adattamento homebrew con tiri 1d6 per sorpresa e iniziativa.",
            istruzione_dm=(
                "All'inizio di un incontro potenzialmente inatteso, tira 1d6 per ciascun lato: "
                "un risultato di 1-2 indica sorpresa. Il lato non sorpreso agisce nel round di sorpresa. "
                "Poi tira 1d6 per l'iniziativa di ciascun lato a ogni round; il risultato più alto agisce "
                "per primo e in caso di parità le azioni sono simultanee."
            ),
            compatibilita="Basic Fantasy RPG (homebrew)",
            implementazione="delegata al DM AI",
            motore="",
        ),
        RegolaAggiuntiva(
            id="abilita_ladro",
            titolo="Abilità del Ladro in percentuale",
            descrizione="Adattamento homebrew con prova percentuale su d100.",
            istruzione_dm=(
                "Quando un Ladro usa un'abilità percentuale riportata nella scheda, usa quel valore come "
                "soglia: il test riesce se il tiro di d100 è pari o inferiore alla percentuale."
            ),
            compatibilita="Basic Fantasy RPG (homebrew)",
            implementazione="delegata al DM AI",
            motore="",
        ),
    )

    @classmethod
    def per_interfaccia(cls) -> list[dict[str, Any]]:
        return [regola.per_interfaccia() for regola in cls.REGOLE]

    @classmethod
    def normalizza_selezione(cls, selezionate: Any) -> list[str]:
        if selezionate is None:
            return []
        if not isinstance(selezionate, list):
            raise ValueError("Le regole aggiuntive devono essere inviate come elenco.")

        regole_disponibili = {regola.id for regola in cls.REGOLE}
        selezione: list[str] = []

        for regola_id in selezionate:
            if not isinstance(regola_id, str) or regola_id not in regole_disponibili:
                raise ValueError("È stata selezionata una regola aggiuntiva non valida.")
            if regola_id not in selezione:
                selezione.append(regola_id)

        return selezione

    @classmethod
    def istruzioni_per_dm(cls, selezionate: Any) -> str:
        ids = cls.normalizza_selezione(selezionate)
        if not ids:
            return ""

        regole = {regola.id: regola for regola in cls.REGOLE}
        dettagli = []

        for regola_id in ids:
            regola = regole[regola_id]
            riga = f"- {regola.titolo}: {regola.istruzione_dm}"
            if regola.motore:
                riga += f" Motore deterministico: {regola.motore}."
            dettagli.append(riga)

        return (
            "\nREGOLE AGGIUNTIVE OPZIONALI ATTIVATE PER QUESTA AVVENTURA.\n"
            "Le regole D&D 5e sono risolte dal motore deterministico `motore_regole.py`.\n"
            "Le regole Basic Fantasy RPG sono adattamenti homebrew delegati al DM AI.\n"
            f"Fonti D&D 5e: {cls.FONTE_5E} ({cls.URL_5E}; {cls.URL_SRD}).\n"
            f"Fonte Basic Fantasy: {cls.FONTE_BASIC_FANTASY} "
            f"({cls.URL_BASIC_FANTASY}; licenza {cls.URL_LICENZA_BASIC_FANTASY}).\n"
            "In caso di conflitto con il modulo caricato, dai priorità al modulo e segnala "
            "l'eventuale decisione al gruppo.\n\n"
            + "\n".join(dettagli)
            + "\n"
        )
