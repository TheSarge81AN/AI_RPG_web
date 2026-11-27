from dataclasses import dataclass


@dataclass(frozen=True)
class RegolaAggiuntiva:
	id: str
	titolo: str
	descrizione: str
	istruzione_dm: str

	def per_interfaccia(self) -> dict:
		return {
			"id": self.id,
			"titolo": self.titolo,
			"descrizione": self.descrizione,
		}


class CatalogoRegoleAggiuntive:
	FONTE = "Basic Fantasy RPG, di Chris Gonnerman e collaboratori (CC BY-SA 4.0)"
	URL_FONTE = "https://www.basicfantasy.org/downloads.html"
	URL_LICENZA = "https://creativecommons.org/licenses/by-sa/4.0/"

	REGOLE = (
		RegolaAggiuntiva(
			id="sorpresa_iniziativa",
			titolo="Sorpresa e iniziativa",
			descrizione="Tiri espliciti di sorpresa e iniziativa a ogni incontro e round di combattimento.",
			istruzione_dm=(
				"All'inizio di un incontro potenzialmente inatteso, tira 1d6 per ciascun lato: "
				"un risultato di 1-2 indica sorpresa. Il lato non sorpreso agisce nel round di sorpresa. "
				"Poi tira 1d6 per l'iniziativa di ciascun lato a ogni round; il risultato più alto agisce "
				"per primo e in caso di parità le azioni sono simultanee. Mostra tiri e ordine. Nella modalità "
				"interattiva chiedi ai giocatori i loro tiri reali senza tirarli al loro posto; nella modalità "
				"classica tira per entrambi i lati. Non applicare la sorpresa quando la situazione non la giustifica."
			),
		),
		RegolaAggiuntiva(
			id="abilita_ladro",
			titolo="Abilità del Ladro in percentuale",
			descrizione="Risolvi le abilità del Ladro usando le percentuali riportate nella scheda.",
			istruzione_dm=(
				"Quando un Ladro usa un'abilità percentuale riportata nella sua scheda, usa quel valore come "
				"soglia: il test riesce se il tiro di d100 è pari o inferiore alla percentuale. Mostra abilità, "
				"soglia, tiro ed esito. Nella modalità interattiva chiedi il tiro al giocatore e attendi il "
				"risultato; nella modalità classica tira il dado e mostra il calcolo. Non inventare percentuali "
				"mancanti e non sostituire questo test con una prova generica di d20."
			),
		),
	)

	@classmethod
	def per_interfaccia(cls) -> list[dict]:
		return [regola.per_interfaccia() for regola in cls.REGOLE]

	@classmethod
	def normalizza_selezione(cls, selezionate) -> list[str]:
		if selezionate is None:
			return []
		if not isinstance(selezionate, list):
			raise ValueError("Le regole aggiuntive devono essere inviate come elenco.")

		regole_disponibili = {regola.id for regola in cls.REGOLE}
		selezione = []
		for regola_id in selezionate:
			if not isinstance(regola_id, str) or regola_id not in regole_disponibili:
				raise ValueError("È stata selezionata una regola aggiuntiva non valida.")
			if regola_id not in selezione:
				selezione.append(regola_id)
		return selezione

	@classmethod
	def istruzioni_per_dm(cls, selezionate) -> str:
		ids = cls.normalizza_selezione(selezionate)
		if not ids:
			return ""

		regole = {regola.id: regola for regola in cls.REGOLE}
		dettagli = "\n".join(
			f"- {regole[regola_id].titolo}: {regole[regola_id].istruzione_dm}"
			for regola_id in ids
		)
		return (
			"\nREGOLE AGGIUNTIVE OPZIONALI ATTIVATE PER QUESTA AVVENTURA. "
			"Sono adattamenti del progetto ispirati al "
			f"{cls.FONTE} ({cls.URL_FONTE}; licenza {cls.URL_LICENZA}); non sostituiscono le regole BECMI di base. "
			"In caso di conflitto con il modulo caricato, dai priorità al modulo e segnala l'eventuale "
			"decisione al gruppo. Queste procedure sono gestite dal DM AI e non validate da un motore "
			"deterministico.\n"
			f"{dettagli}\n"
		)
