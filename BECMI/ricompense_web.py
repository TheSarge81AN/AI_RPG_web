"""Protocollo riservato al DM per il registro delle ricompense web."""

import json
import logging
import re
from uuid import uuid4

from BECMI import ricompense


MARKER = re.compile(r"\[RICOMPENSA DM:\s*([^\]\r\n]*)\]", re.IGNORECASE)
INCONTRO_MARKER = re.compile(r"\[INCONTRO DM:\s*([^\]\r\n]*)\]", re.IGNORECASE)
ID_EVENTO = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}\Z")
NUOVO_INCONTRO = re.compile(r"\+[1-9][0-9]{0,3}\Z")
RIEPILOGO_RICOMPENSE = re.compile(
	r"(?im)^\[Ricompense - risultato del motore\][ \t]*(?:\r?\n(?![ \t]*\r?$)[^\r\n]+)*"
	r"(?:\r?\n[ \t]*\r?\n)?"
)
AVVISI_RICOMPENSE = re.compile(
	r"(?im)^\[(?:Le ricompense della scena iniziale non sono state applicate|"
	r"Nessun evento di ricompensa è stato registrato durante la domanda fuori gioco|"
	r"Il catalogo delle ricompense del modulo non è stato riconosciuto|"
	r"\d+ voci del catalogo ricompense non sono state riconosciute)[^\]\r\n]*\][ \t]*$"
)
VALORI_MOSTRO = re.compile(
	r"[ \t]*\(\s*GS\s*\d+(?:/\d+)?(?:\s*[,;]\s*\d+\s*(?:PE|XP|PX|MO|monete(?: d'oro)?)"
	r"(?:\s+(?:ciascun[oa]|a testa|in totale))?)*\s*\)", re.IGNORECASE
)
logger = logging.getLogger(__name__)


CATALOGO_PROMPT = (
	"Analizza il modulo riservato e restituisci soltanto un array JSON di eventi di ricompensa "
	"esplicitamente previsti, senza narrazione o Markdown. Ogni oggetto deve avere id ASCII unico "
	"e stabile riferito alla scena, tipo (obiettivo, tesoro o oggetto), descrizione breve. "
	"Escludi mostri e incontri: vengono registrati durante il gioco quando compaiono. "
	"Per obiettivo o tesoro indica valore intero rispettivamente in PE o MO; per oggetto indica "
	"il nome nel campo oggetto senza specificare destinatario. Non inventare valori. "
	"Se il valore non è esplicitamente noto, usa null. Non includere eventi immaginati "
	"o già avvenuti. Se non ci sono eventi riconoscibili restituisci []."
)


def interpreta_catalogo(testo):
	if not isinstance(testo, str):
		raise ValueError("Il catalogo delle ricompense non è una risposta testuale.")
	testo = testo.strip()
	if testo.startswith("```"):
		testo = re.sub(r"^```(?:json)?\s*|\s*```$", "", testo, flags=re.IGNORECASE).strip()
	try:
		eventi = json.loads(testo)
	except json.JSONDecodeError as exc:
		raise ValueError("Il DM non ha restituito un catalogo JSON valido.") from exc
	if not isinstance(eventi, list) or len(eventi) > 1000:
		raise ValueError("Il catalogo delle ricompense non è un elenco valido.")
	return eventi


def registra_catalogo(conn, adventure_id, eventi):
	salvati = scartati = 0
	for evento in eventi:
		if isinstance(evento, dict) and evento.get('tipo') == 'mostro':
			continue
		if (not isinstance(evento, dict) or not isinstance(evento.get('id'), str)
				or not ID_EVENTO.fullmatch(evento['id']) or not isinstance(evento.get('descrizione'), str)
				or len(evento['descrizione']) > 200):
			scartati += 1
			continue
		try:
			result = ricompense.salva_previsione(conn, adventure_id, evento)
		except ricompense.ErroreRicompensa:
			scartati += 1
			continue
		if result['duplicato']:
			scartati += 1
		else:
			salvati += 1
	return salvati, scartati


def prompt(conn, adventure_id):
	rows = conn.execute(
		"SELECT evento_id, tipo, descrizione, cr, quantita, valore, dettagli, stato "
		"FROM ricompense_avventura WHERE avventura_id = ? ORDER BY evento_id", (adventure_id,)
	).fetchall()
	known = []
	for row in rows:
		details = json.loads(row['dettagli'])
		if row['tipo'] == 'mostro' and row['stato'] == 'previsto' and details.get('incontro_comparso') is False:
			continue
		known.append(dict(row, dettagli=details))
	return istruzioni(known)


def istruzioni(known):
	return (
		"\nRICOMPENSE RISERVATE AL MOTORE: non mostrare né anticipare il registro. "
		"Nella narrazione ometti il GS, i PE e le monete da distribuire per i mostri e ogni stato della ricompensa, "
		"anche dopo l'uccisione. Queste informazioni appartengono solo ai marcatori riservati. "
		"Per un evento realmente completato ORA, emetti una sola riga "
		"[RICOMPENSA DM: id|tipo|descrizione|valore|quantita|Nome1,Nome2]. "
		"Tipo mostro: valore è il GS SRD (1/8, 1/4, 1/2, 1..30 o 0:0/0:10); "
		"quantita è il numero di mostri neutralizzati. Tipo obiettivo: valore è il totale PE deciso "
		"dal DM; tipo tesoro: valore è il totale MO effettivamente raccolto; per entrambi quantita=1. "
		"Tipo oggetto: descrizione è il nome preciso dell'oggetto, valore è il nome del destinatario, "
		"quantita=1; includi il destinatario tra i partecipanti. Non usare ESITO DM: OGGETTO. "
		"Indica solo i partecipanti effettivi tra i membri vivi del party. Il motore ripartisce e "
		"applica i PE: non modificarli nei riquadri. Non emettere un tesoro anche come ESITO DM: TESORO. "
		"Per le ricompense diverse dai mostri usa l'id esatto del registro o, per un evento nuovo, "
		"crea un id stabile e specifico dell'occorrenza. Quando i mostri compaiono, emetti subito "
		"[INCONTRO DM: id|descrizione|GS|quantita], con GS come sopra oppure ? se ignoto. "
		"Per un incontro nuovo usa +1 come id provvisorio (+2, +3 se più gruppi compaiono nello stesso turno), "
		"anche se è previsto dal modulo o esistono mostri simili nel registro. Rendi la descrizione specifica della scena. "
		"Il motore registra la comparsa e assegna l'id definitivo: per il premio copia l'id definitivo "
		"e la descrizione dell'incontro corrispondente dal registro aggiornato. Non ripetere il marcatore per incontri già comparsi. "
		"Non emettere il premio nello stesso turno della comparsa o della registrazione dell'incontro. "
		"Emetti il premio soltanto in un turno successivo, dopo la morte di tutti i mostri del gruppo. "
		"Non assegnare mai premi per eventi soltanto previsti, falliti o già registrati nella cronaca. "
		"Non usare marcatori per pagamenti o trasferimenti. Se GS o evento sono incerti, segnala la "
		"necessità di verifica solo attraverso il marcatore d'incontro con GS ignoto. Registro riservato (non divulgarlo): "
		+ json.dumps(known, ensure_ascii=False) + "\n"
	)


def pulisci_narrazione(response):
	response = INCONTRO_MARKER.sub('', MARKER.sub('', response))
	response = RIEPILOGO_RICOMPENSE.sub('', response)
	response = AVVISI_RICOMPENSE.sub('', response)
	return VALORI_MOSTRO.sub('', response).strip()


def applica(conn, adventure, party, response, bonus_mo, consentito=True):
	matches = list(MARKER.finditer(response))
	encounters = list(INCONTRO_MARKER.finditer(response))
	response = pulisci_narrazione(response)
	if not matches and not encounters:
		return response
	reports = []
	incontri_registrati_ora = set()
	marcatori_incontro = set()
	for marker in encounters:
		parts = [part.strip() for part in marker.group(1).split('|')]
		if len(parts) != 4:
			reports.append("Incontro non registrato: formato del DM non valido.")
			continue
		eid, description, cr, count = parts
		nuovo = NUOVO_INCONTRO.fullmatch(eid)
		if (not consentito or not (nuovo or ID_EVENTO.fullmatch(eid)) or not description or len(description) > 200
				or not count.isascii() or not count.isdigit() or not 1 <= int(count) <= 10000):
			reports.append("Incontro non registrato: indicazioni non valide; chiedi verifica al DM.")
			continue
		if tuple(parts) in marcatori_incontro:
			continue
		marcatori_incontro.add(tuple(parts))
		event = {'id': f'incontro-{uuid4().hex}' if nuovo else eid, 'tipo': 'mostro', 'descrizione': description,
				 'cr': None if cr == '?' else cr, 'quantita': int(count)}
		if cr.startswith('0:'):
			event.update(cr='0', pe_gs_0=int(cr[2:]) if cr[2:] in ('0', '10') else -1)
		try:
			result = ricompense.salva_previsione(conn, adventure['id'], event, incontro_comparso=True)
			registrato = not result['duplicato']
			if result['duplicato']:
				stesso_incontro = (
					result['tipo'] == 'mostro'
					and result['quantita'] == event['quantita']
					and result['descrizione'].casefold() == description.casefold()
					and (result['cr'] is None or event['cr'] is None or result['cr'] == event['cr'])
					and (event['cr'] != '0' or result['valore'] in (None, event['pe_gs_0']))
				)
				if stesso_incontro:
					registrato = ricompense.conferma_comparsa(conn, adventure['id'], event)
				else:
					event['id'] = f'incontro-{uuid4().hex}'
					result = ricompense.salva_previsione(conn, adventure['id'], event, incontro_comparso=True)
					registrato = not result['duplicato']
		except ricompense.ErroreRicompensa as exc:
			reports.append(f"Incontro non registrato: {exc}.")
			continue
		if registrato:
			incontri_registrati_ora.update((eid, event['id']))
	by_name = {h['nome'].casefold(): h for h in party if not h.get('deceduto')}
	for match in matches:
		fields = [part.strip() for part in match.group(1).split('|')]
		if len(fields) != 6:
			reports.append("Ricompensa non registrata: formato del DM non valido.")
			continue
		eid, kind, description, value, count, names = fields
		kind = kind.casefold()
		if kind == 'mostro' and eid in incontri_registrati_ora:
			reports.append("Premio non registrato: l'incontro è stato registrato in questo turno; attendi la neutralizzazione.")
			continue
		keys = [name.strip().casefold() for name in names.split(',')]
		if (not consentito or not ID_EVENTO.fullmatch(eid) or not description or len(description) > 200
				or kind not in ('mostro', 'obiettivo', 'tesoro', 'oggetto') or not count.isascii() or not count.isdigit()
				or int(count) < 1 or int(count) > 10000 or not keys or len(set(keys)) != len(keys)
				or any(key not in by_name for key in keys)):
			reports.append("Ricompensa non registrata: evento o partecipanti non validi; chiedi verifica al DM.")
			continue
		participants = [by_name[key]['nome'] for key in keys]
		leader = next((name for name in participants if name.casefold() == str(adventure.get('eroe', '')).casefold()), participants[0])
		event = {'id': eid, 'tipo': kind, 'descrizione': description}
		destinatario = None
		if kind == 'oggetto':
			if int(count) != 1 or value.casefold() not in keys:
				reports.append("Oggetto non registrato: destinatario o quantità non validi.")
				continue
			destinatario = by_name[value.casefold()]['nome']
			event['oggetto'] = description
		elif kind == 'mostro':
			if value.startswith('0:'):
				event.update(cr='0', pe_gs_0=int(value[2:]) if value[2:] in ('0', '10') else -1)
			else:
				event['cr'] = value
			event['quantita'] = int(count)
		elif value.isascii() and value.isdigit() and int(count) == 1:
			event['valore'] = int(value)
		else:
			reports.append("Ricompensa non registrata: importo o quantità non validi.")
			continue
		existing = conn.execute(
			"SELECT tipo, descrizione, cr, quantita, valore, dettagli, stato FROM ricompense_avventura WHERE avventura_id = ? AND evento_id = ?",
			(adventure['id'], eid),
		).fetchone()
		if kind == 'mostro' and existing is None:
			reports.append("PE non registrati: l'incontro non è stato identificato nel registro; chiedi verifica al DM.")
			continue
		if existing and existing['stato'] == 'previsto':
			compatible = existing['tipo'] == kind and existing['quantita'] == int(count)
			if kind == 'mostro':
				comparso = json.loads(existing['dettagli']).get('incontro_comparso')
				if comparso is False:
					reports.append("PE non registrati: l'incontro è previsto dal modulo ma non è ancora comparso.")
					continue
				if comparso is True:
					compatible = compatible and existing['descrizione'].casefold() == description.casefold()
				compatible = compatible and (existing['cr'] is None or existing['cr'] == event['cr'])
				if event['cr'] == '0' and existing['valore'] is not None:
					compatible = compatible and existing['valore'] == event['pe_gs_0']
			elif kind == 'oggetto':
				compatible = compatible and json.loads(existing['dettagli'])['oggetto'].casefold() == description.casefold()
			else:
				compatible = compatible and (existing['valore'] is None or existing['valore'] == event.get('valore'))
			if not compatible:
				reports.append("Ricompensa non registrata: l'evento non coincide con la previsione; chiedi verifica al DM.")
				continue
			event['descrizione'] = existing['descrizione']
			event['quantita'] = int(count)
		try:
			result = ricompense.applica_evento(conn, adventure['id'], event, participants, leader,
												   bonus_mo=bool(bonus_mo and kind == 'tesoro'), destinatario=destinatario)
		except ricompense.ErroreRicompensa as exc:
			reports.append(f"Ricompensa non registrata: {exc}.")
			continue
		if result['duplicato']:
			continue
		for quota in result['quote']:
			hero = by_name[quota['nome'].casefold()]
			hero['pe'], hero['mo'] = quota['saldo_pe'], quota['saldo_mo']
			hero.setdefault('equip', []).extend(quota['oggetti'])
	for hero in party:
		pattern = rf"(\[\s*{re.escape(hero['nome'])}\s*\|[^\]\r\n]*?\|\s*MO:\s*)\d+(\s*\|\s*PE:\s*)\d+"
		response = re.sub(pattern, lambda m: f"{m.group(1)}{hero['mo']}{m.group(2)}{hero['pe']}", response, flags=re.IGNORECASE)
	if reports:
		logger.info("Registro ricompense avventura %s: %s", adventure['id'], " ".join(reports))
	return response
