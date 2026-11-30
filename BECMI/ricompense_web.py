"""Protocollo riservato al DM per il registro delle ricompense web."""

import json
import re

from BECMI import ricompense


MARKER = re.compile(r"\[RICOMPENSA DM:\s*([^\]\r\n]*)\]", re.IGNORECASE)
INCONTRO_MARKER = re.compile(r"\[INCONTRO DM:\s*([^\]\r\n]*)\]", re.IGNORECASE)
ID_EVENTO = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,79}\Z")


CATALOGO_PROMPT = (
	"Analizza il modulo riservato e restituisci soltanto un array JSON di eventi di ricompensa "
	"esplicitamente previsti, senza narrazione o Markdown. Ogni oggetto deve avere id ASCII unico "
	"e stabile riferito a stanza e incontro, tipo (mostro, obiettivo, tesoro o oggetto), descrizione breve. "
	"Per un mostro indica cr come stringa SRD (1/8, 1/4, 1/2, 1..30 o 0), quantita intera; "
	"per GS 0 indica pe_gs_0 0 o 10 solo se noto, altrimenti usa cr null. "
	"Per obiettivo o tesoro indica valore intero rispettivamente in PE o MO; per oggetto indica "
	"il nome nel campo oggetto senza specificare destinatario. Non convertire i dadi vita BECMI in GS e non inventare valori. "
	"Se il valore o il GS non sono esplicitamente noti, usa null. Non includere eventi immaginati "
	"o già avvenuti; registra separatamente eventi distinti e usa quantità solo per un gruppo "
	"che viene neutralizzato interamente insieme. Se non ci sono eventi riconoscibili restituisci []."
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
	known = [dict(row) for row in rows]
	return (
		"\nRICOMPENSE RISERVATE AL MOTORE: non mostrare né anticipare il registro. "
		"Per un evento realmente completato ORA, emetti una sola riga "
		"[RICOMPENSA DM: id|tipo|descrizione|valore|quantita|Nome1,Nome2]. "
		"Tipo mostro: valore è il GS SRD (1/8, 1/4, 1/2, 1..30 o 0:0/0:10); "
		"quantita è il numero di mostri neutralizzati. Tipo obiettivo: valore è il totale PE deciso "
		"dal DM; tipo tesoro: valore è il totale MO effettivamente raccolto; per entrambi quantita=1. "
		"Tipo oggetto: descrizione è il nome preciso dell'oggetto, valore è il nome del destinatario, "
		"quantita=1; includi il destinatario tra i partecipanti. Non usare ESITO DM: OGGETTO. "
		"Indica solo i partecipanti effettivi tra i membri vivi del party. Il motore ripartisce e "
		"applica i PE: non modificarli nei riquadri. Non emettere un tesoro anche come ESITO DM: TESORO. "
		"Usa l'id previsto esatto per un evento previsto, solo quando è interamente completato; "
		"per eventi nuovi crea un id stabile e specifico dell'occorrenza, diverso per incontri distinti. "
		"Quando introduci un incontro nuovo, anche casuale, non ancora nel registro, emetti subito "
		"[INCONTRO DM: id|descrizione|GS|quantita], con GS come sopra oppure ? se ignoto. "
		"Questo registra soltanto l'incontro: riusa lo stesso id nel premio dopo la neutralizzazione. "
		"Non emettere il premio nello stesso turno della comparsa o della registrazione dell'incontro. "
		"Emetti il premio soltanto in un turno successivo, dopo la neutralizzazione dell'intero gruppo. "
		"Non assegnare mai premi per eventi soltanto previsti, falliti o già registrati nella cronaca. "
		"Non usare marcatori per pagamenti o trasferimenti. Se GS o evento sono incerti, segnala la "
		"necessità di verifica senza assegnare PE. Registro riservato (non divulgarlo): "
		+ json.dumps(known, ensure_ascii=False) + "\n"
	)


def applica(conn, adventure, party, response, bonus_mo, consentito=True):
	matches = list(MARKER.finditer(response))
	encounters = list(INCONTRO_MARKER.finditer(response))
	response = INCONTRO_MARKER.sub("", MARKER.sub("", response)).strip()
	if not matches and not encounters:
		return response
	reports = []
	incontri_registrati_ora = set()
	for marker in encounters:
		parts = [part.strip() for part in marker.group(1).split('|')]
		if len(parts) != 4:
			reports.append("Incontro non registrato: formato del DM non valido.")
			continue
		eid, description, cr, count = parts
		if (not consentito or not ID_EVENTO.fullmatch(eid) or not description or len(description) > 200
				or not count.isascii() or not count.isdigit() or not 1 <= int(count) <= 10000):
			reports.append("Incontro non registrato: indicazioni non valide; chiedi verifica al DM.")
			continue
		event = {'id': eid, 'tipo': 'mostro', 'descrizione': description,
				 'cr': None if cr == '?' else cr, 'quantita': int(count)}
		if cr.startswith('0:'):
			event.update(cr='0', pe_gs_0=int(cr[2:]) if cr[2:] in ('0', '10') else -1)
		try:
			result = ricompense.salva_previsione(conn, adventure['id'], event)
		except ricompense.ErroreRicompensa as exc:
			reports.append(f"Incontro non registrato: {exc}.")
			continue
		if result['duplicato']:
			if result['tipo'] != 'mostro' or result['quantita'] != int(count) or (result['cr'] is not None and result['cr'] != event['cr']):
				reports.append("Incontro non registrato: identificativo già utilizzato per un altro evento.")
		else:
			incontri_registrati_ora.add(eid)
			reports.append("Incontro registrato; nessun PE assegnato prima della neutralizzazione.")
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
			reports.append(f"Evento {eid} già registrato: nessuna nuova ricompensa.")
			continue
		for quota in result['quote']:
			hero = by_name[quota['nome'].casefold()]
			hero['pe'], hero['mo'] = quota['saldo_pe'], quota['saldo_mo']
			hero.setdefault('equip', []).extend(quota['oggetti'])
		reports.append(result['report'])
	for hero in party:
		pattern = rf"(\[\s*{re.escape(hero['nome'])}\s*\|[^\]\r\n]*?\|\s*MO:\s*)\d+(\s*\|\s*PE:\s*)\d+"
		response = re.sub(pattern, lambda m: f"{m.group(1)}{hero['mo']}{m.group(2)}{hero['pe']}", response, flags=re.IGNORECASE)
	if not reports:
		return response
	return response + "\n\n[Ricompense - risultato del motore]\n" + "\n".join(reports)
