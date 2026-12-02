"""Motore di ricompense persistenti, indipendente dall'interfaccia.

Chiamare crea_schema(conn) una volta. salva_previsione(conn, avventura_id,
evento) registra i soli dati evento, senza partecipanti, bonus o quote.
applica_evento(conn, avventura_id, evento_o_id, partecipanti, leader,
bonus_mo=False, destinatario=None) usa i dati previsti e il party corrente;
se l'evento non esiste, lo crea e applica nella stessa transazione. Un ID va
generato dal chiamante e identifica una singola occorrenza fra riavvii.

Evento: {'id': str, 'tipo': 'mostro'|'obiettivo'|'tesoro'|'oggetto', 'descrizione': str}.
Mostro: 'cr' (0, 1/8, 1/4, 1/2, 1..30), 'quantita' (default 1), e
'pe_gs_0' obbligatorio (0 o 10) per CR 0. Il CR può essere None.
Obiettivo: 'valore' in PE (può essere None);
tesoro: 'valore' in MO (può essere None) e facoltativamente 'oggetti': lista con
'nome' e 'destinatario' (deve partecipare all'applicazione). bonus_mo=True
assegna 1 PE per MO. Oggetto: 'oggetto' indica il nome; il destinatario
si specifica solo ad applica_evento tramite destinatario=nome, tra i partecipanti.
Un evento oggetto assegna un solo oggetto e nessun PE o MO.
L'incertezza va indicata esplicitamente con None, non omettendo il campo.
Per completare una previsione incerta, passare ad applica_evento un mapping
con id, tipo, quantita e il solo campo incerto esplicito (cr o valore; per
cr=0 anche pe_gs_0). Eventuali altri dati forniti devono coincidere con quelli
previsti. Il completamento e l'applicazione sono atomici.
Ogni valore e quantità sono interi non negativi, tranne quantità che è positiva.
Partecipanti sono nomi esatti, distinti ed esistenti; il chiamante decide chi è
ammissibile (per esempio se escludere i deceduti). Il leader è un partecipante.

Restituisce un dizionario con stato, duplicato, totali, quote (inclusi saldi
correnti pe/mo e oggetti assegnati) e report testuale. La registrazione ritorna
stato previsto e quote vuote; l'applicazione ritorna stato applicato.
Per un tesoro previsto pe_totali è None finché il bonus non viene scelto.
Se è già aperta una transazione usa un savepoint: il chiamante deve confermare o
annullare la transazione esterna, e i saldi sono provvisori fino al commit.
Usare connessioni distinte per operazioni concorrenti, oppure DatabaseConnection
che serializza l'intera operazione sul proprio lock. Foreign key SQLite attive.
"""

import json
from contextlib import contextmanager, nullcontext


XP_GS = {
	'1/8': 25, '1/4': 50, '1/2': 100,
	'1': 200, '2': 450, '3': 700, '4': 1100, '5': 1800,
	'6': 2300, '7': 2900, '8': 3900, '9': 5000, '10': 5900,
	'11': 7200, '12': 8400, '13': 10000, '14': 11500,
	'15': 13000, '16': 15000, '17': 18000, '18': 20000,
	'19': 22000, '20': 25000, '21': 33000, '22': 41000,
	'23': 50000, '24': 62000, '25': 75000, '26': 90000,
	'27': 105000, '28': 120000, '29': 135000, '30': 155000,
}
_MAX = 2**63 - 1


class ErroreRicompensa(ValueError):
	"""Dati della ricompensa o stato non validi."""


@contextmanager
def _transazione(conn):
	# DatabaseConnection serializza la transazione intera, non solo ogni query.
	lock = getattr(conn, '_lock', None)
	with lock if lock is not None else nullcontext():
		raw = getattr(conn, '_raw', conn)
		remote = bool(getattr(conn, 'remote', False))
		if remote:
			status = int(raw.info.transaction_status)
			if status not in (0, 2):
				raise ErroreRicompensa('Transazione PostgreSQL non utilizzabile')
			attiva = status == 2
		else:
			attiva = raw.in_transaction
		if attiva:
			conn.execute('SAVEPOINT ricompense_operazione')
		else:
			conn.execute('BEGIN' if remote else 'BEGIN IMMEDIATE')
		try:
			yield
			if attiva:
				conn.execute('RELEASE SAVEPOINT ricompense_operazione')
			else:
				conn.commit()
		except BaseException:
			if attiva:
				conn.execute('ROLLBACK TO SAVEPOINT ricompense_operazione')
				conn.execute('RELEASE SAVEPOINT ricompense_operazione')
			else:
				conn.rollback()
			raise


def crea_schema(conn):
	"""Crea le tabelle idempotentemente, senza confermare transazioni esterne."""
	with _transazione(conn):
		conn.execute('''CREATE TABLE IF NOT EXISTS ricompense_avventura (
			avventura_id TEXT NOT NULL, evento_id TEXT NOT NULL,
			tipo TEXT NOT NULL CONSTRAINT ricompense_avventura_tipo_check CHECK (tipo IN ('mostro', 'obiettivo', 'tesoro', 'oggetto')),
			descrizione TEXT NOT NULL, cr TEXT, quantita INTEGER NOT NULL CHECK (quantita > 0),
			valore INTEGER CHECK (valore >= 0),
			dettagli TEXT NOT NULL, stato TEXT NOT NULL CHECK (stato IN ('previsto', 'applicato')),
			PRIMARY KEY (avventura_id, evento_id),
			FOREIGN KEY (avventura_id) REFERENCES avventure(id) ON DELETE CASCADE
		)''')
		conn.execute('''CREATE TABLE IF NOT EXISTS quote_ricompense (
			avventura_id TEXT NOT NULL, evento_id TEXT NOT NULL,
			personaggio_id INTEGER NOT NULL, nome TEXT NOT NULL,
			pe INTEGER NOT NULL CHECK (pe >= 0), mo INTEGER NOT NULL CHECK (mo >= 0),
			oggetti TEXT NOT NULL,
			PRIMARY KEY (avventura_id, evento_id, personaggio_id),
			FOREIGN KEY (avventura_id, evento_id) REFERENCES ricompense_avventura(avventura_id, evento_id) ON DELETE CASCADE,
			FOREIGN KEY (personaggio_id) REFERENCES personaggi(id) ON DELETE CASCADE
		)''')

		if getattr(conn, 'remote', False):
			conn.execute('ALTER TABLE ricompense_avventura ALTER COLUMN valore DROP NOT NULL')
			constraint = conn.execute('''SELECT pg_get_constraintdef(oid) FROM pg_constraint
				WHERE conrelid = 'ricompense_avventura'::regclass AND conname = ?''',
				('ricompense_avventura_tipo_check',)).fetchone()
			if constraint is None or "'oggetto'" not in constraint[0]:
				conn.execute('ALTER TABLE ricompense_avventura DROP CONSTRAINT IF EXISTS ricompense_avventura_tipo_check')
				conn.execute("ALTER TABLE ricompense_avventura ADD CONSTRAINT ricompense_avventura_tipo_check CHECK (tipo IN ('mostro', 'obiettivo', 'tesoro', 'oggetto'))")
		else:
			_migra_schema_sqlite(conn)


def _migra_schema_sqlite(conn):
	colonne = conn.execute('PRAGMA table_info(ricompense_avventura)').fetchall()
	definizione = conn.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'ricompense_avventura'").fetchone()[0]
	if not any(row[1] == 'valore' and row[3] for row in colonne) and "'oggetto'" in definizione:
		return
	# La migrazione conserva tutte le quote e rifiuta riferimenti esterni inattesi.
	tabelle = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
	for tabella in (r[0] for r in tabelle):
		if tabella in ('ricompense_avventura', 'quote_ricompense'):
			continue
		nome_sql = tabella.replace('"', '""')
		for fk in conn.execute(f'PRAGMA foreign_key_list("{nome_sql}")').fetchall():
			if fk[2] in ('ricompense_avventura', 'quote_ricompense'):
				raise ErroreRicompensa('Migrazione schema impedita da foreign key esterna')
	oggetti_schema = conn.execute("SELECT sql FROM sqlite_master WHERE type IN ('index', 'trigger') "
		"AND tbl_name IN ('ricompense_avventura', 'quote_ricompense') AND sql IS NOT NULL").fetchall()
	conn.execute('''CREATE TABLE ricompense_avventura_migrazione (
		avventura_id TEXT NOT NULL, evento_id TEXT NOT NULL,
		tipo TEXT NOT NULL CONSTRAINT ricompense_avventura_tipo_check CHECK (tipo IN ('mostro', 'obiettivo', 'tesoro', 'oggetto')),
		descrizione TEXT NOT NULL, cr TEXT, quantita INTEGER NOT NULL CHECK (quantita > 0),
		valore INTEGER CHECK (valore >= 0), dettagli TEXT NOT NULL,
		stato TEXT NOT NULL CHECK (stato IN ('previsto', 'applicato')),
		PRIMARY KEY (avventura_id, evento_id),
		FOREIGN KEY (avventura_id) REFERENCES avventure(id) ON DELETE CASCADE)''')
	conn.execute('INSERT INTO ricompense_avventura_migrazione SELECT * FROM ricompense_avventura')
	conn.execute('''CREATE TABLE quote_ricompense_migrazione (
		avventura_id TEXT NOT NULL, evento_id TEXT NOT NULL, personaggio_id INTEGER NOT NULL,
		nome TEXT NOT NULL, pe INTEGER NOT NULL CHECK (pe >= 0), mo INTEGER NOT NULL CHECK (mo >= 0),
		oggetti TEXT NOT NULL, PRIMARY KEY (avventura_id, evento_id, personaggio_id),
		FOREIGN KEY (avventura_id, evento_id) REFERENCES ricompense_avventura_migrazione(avventura_id, evento_id) ON DELETE CASCADE,
		FOREIGN KEY (personaggio_id) REFERENCES personaggi(id) ON DELETE CASCADE)''')
	conn.execute('INSERT INTO quote_ricompense_migrazione SELECT * FROM quote_ricompense')
	conn.execute('DROP TABLE quote_ricompense')
	conn.execute('DROP TABLE ricompense_avventura')
	conn.execute('ALTER TABLE ricompense_avventura_migrazione RENAME TO ricompense_avventura')
	conn.execute('ALTER TABLE quote_ricompense_migrazione RENAME TO quote_ricompense')
	for oggetto in oggetti_schema:
		conn.execute(oggetto[0])


def _testo(valore, campo):
	if not isinstance(valore, str) or not valore.strip() or valore != valore.strip():
		raise ErroreRicompensa(f'{campo} deve essere una stringa non vuota senza spazi ai bordi')
	return valore


def _intero(valore, campo, minimo=0):
	if type(valore) is not int or not minimo <= valore <= _MAX:
		raise ErroreRicompensa(f'{campo} deve essere un intero tra {minimo} e {_MAX}')
	return valore


def _prepara(evento):
	if not isinstance(evento, dict):
		raise ErroreRicompensa('evento deve essere un mapping')
	campi = {'id', 'tipo', 'descrizione', 'cr', 'quantita', 'pe_gs_0', 'valore', 'oggetti', 'oggetto'}
	if set(evento) - campi:
		raise ErroreRicompensa('Campi evento sconosciuti')
	eid = _testo(evento.get('id'), 'id')
	tipo = evento.get('tipo')
	if tipo not in ('mostro', 'obiettivo', 'tesoro', 'oggetto'):
		raise ErroreRicompensa('Tipo evento non valido')
	descrizione = _testo(evento.get('descrizione'), 'descrizione')
	quantita = _intero(evento.get('quantita', 1), 'quantita', 1)
	cr = None
	oggetti = []
	if tipo != 'oggetto' and 'oggetto' in evento:
		raise ErroreRicompensa('Campo oggetto consentito solo per tipo oggetto')
	if tipo == 'oggetto':
		if quantita != 1 or any(k in evento for k in ('cr', 'pe_gs_0', 'valore', 'oggetti')):
			raise ErroreRicompensa('Campi non validi per oggetto')
		_testo(evento.get('oggetto'), 'oggetto')
		return eid, tipo, descrizione, None, quantita, 0, 0, 0, oggetti
	if tipo == 'mostro':
		if any(k in evento for k in ('valore', 'oggetti')):
			raise ErroreRicompensa('Campi non validi per mostro')
		if 'cr' not in evento:
			raise ErroreRicompensa('Specificare cr, anche None se ignoto')
		c = evento['cr']
		if c is None:
			if 'pe_gs_0' in evento:
				raise ErroreRicompensa('pe_gs_0 non pertinente per GS ignoto')
			return eid, tipo, descrizione, None, quantita, None, None, 0, oggetti
		if type(c) not in (int, str):
			raise ErroreRicompensa('GS non valido')
		cr = str(c)
		if cr == '0':
			valore = _intero(evento.get('pe_gs_0'), 'pe_gs_0')
			if valore not in (0, 10):
				raise ErroreRicompensa('GS 0 richiede pe_gs_0 pari a 0 o 10')
		else:
			if cr not in XP_GS or 'pe_gs_0' in evento:
				raise ErroreRicompensa('GS non valido o pe_gs_0 non pertinente')
			valore = XP_GS[cr]
		pe, mo = valore * quantita, 0
	else:
		if quantita != 1 or any(k in evento for k in ('cr', 'pe_gs_0')):
			raise ErroreRicompensa('Campi non validi per questo tipo')
		if 'valore' not in evento:
			raise ErroreRicompensa('Specificare valore, anche None se ignoto')
		valore = evento['valore']
		if valore is not None:
			_intero(valore, 'valore')
		pe, mo = (valore, 0) if tipo == 'obiettivo' else (None, valore)
		if tipo == 'obiettivo' and 'oggetti' in evento:
			raise ErroreRicompensa('Oggetti consentiti solo per tesoro')
		if tipo == 'tesoro':
			oggetti = evento.get('oggetti', [])
			if not isinstance(oggetti, list):
				raise ErroreRicompensa('oggetti deve essere una lista')
			for item in oggetti:
				if not isinstance(item, dict) or set(item) != {'nome', 'destinatario'}:
					raise ErroreRicompensa('Oggetto non valido')
				_testo(item['nome'], 'nome oggetto')
				_testo(item['destinatario'], 'destinatario oggetto')
	if pe is not None:
		_intero(pe, 'PE totali')
	return eid, tipo, descrizione, cr, quantita, valore, pe, mo, oggetti


def _registra(conn, avventura_id, evento, incontro_comparso=None):
	eid, tipo, desc, cr, quantita, valore, pe, mo, oggetti = _prepara(evento)
	if not conn.execute('SELECT 1 FROM avventure WHERE id = ?', (avventura_id,)).fetchone():
		raise ErroreRicompensa('Avventura inesistente')
	dati = {'oggetti': oggetti, 'pe_totali': pe, 'mo_totali': mo}
	if tipo == 'mostro' and incontro_comparso is not None:
		dati['incontro_comparso'] = incontro_comparso
	if tipo == 'oggetto':
		dati['oggetto'] = evento['oggetto']
	dettagli = json.dumps(dati, ensure_ascii=False)
	cur = conn.execute('''INSERT INTO ricompense_avventura
		(avventura_id, evento_id, tipo, descrizione, cr, quantita, valore, dettagli, stato)
		VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'previsto')
		ON CONFLICT (avventura_id, evento_id) DO NOTHING''',
		(avventura_id, eid, tipo, desc, cr, quantita, valore, dettagli))
	return cur.rowcount != 0


def _partecipanti(conn, partecipanti, leader, bonus_mo, tipo, oggetti):
	if not isinstance(partecipanti, (list, tuple)) or not partecipanti:
		raise ErroreRicompensa('Elenco partecipanti vuoto o non valido')
	nomi = [_testo(n, 'partecipante') for n in partecipanti]
	if len(set(nomi)) != len(nomi):
		raise ErroreRicompensa('Partecipanti duplicati')
	if _testo(leader, 'leader') not in nomi:
		raise ErroreRicompensa('Il leader deve partecipare')
	if type(bonus_mo) is not bool:
		raise ErroreRicompensa('bonus_mo deve essere booleano')
	if bonus_mo and tipo != 'tesoro':
		raise ErroreRicompensa('bonus_mo è consentito solo per tesoro')
	if any(item['destinatario'] not in nomi for item in oggetti):
		raise ErroreRicompensa('Destinatario oggetto non partecipante')
	personaggi = []
	for nome in nomi:
		row = conn.execute('SELECT id FROM personaggi WHERE nome = ?', (nome,)).fetchone()
		if row is None:
			raise ErroreRicompensa(f'Partecipante inesistente: {nome}')
		personaggi.append((row[0], nome))
	return sorted(personaggi)


def _risultato(conn, avventura_id, eid, duplicato):
	row = conn.execute('''SELECT tipo, descrizione, cr, quantita, valore, dettagli, stato
						  FROM ricompense_avventura WHERE avventura_id = ? AND evento_id = ?''',
					   (avventura_id, eid)).fetchone()
	if row is None:
		raise ErroreRicompensa('Evento previsto inesistente')
	dettagli = json.loads(row[5])
	quote = []
	for q in conn.execute('''SELECT q.personaggio_id, q.nome, q.pe, q.mo, q.oggetti, p.pe, p.mo
		FROM quote_ricompense q JOIN personaggi p ON p.id = q.personaggio_id
		WHERE q.avventura_id = ? AND q.evento_id = ? ORDER BY q.personaggio_id''', (avventura_id, eid)).fetchall():
		quote.append({'personaggio_id': q[0], 'nome': q[1], 'pe': q[2], 'mo': q[3],
					  'oggetti': json.loads(q[4]), 'saldo_pe': q[5], 'saldo_mo': q[6]})
	report = f"Ricompensa {row[1]}: {row[6]}" + (' (duplicato)' if duplicato else '')
	for q in quote:
		report += f"\n{q['nome']}: +{q['pe']} PE, +{q['mo']} MO"
		if q['oggetti']:
			report += '; oggetti: ' + ', '.join(q['oggetti'])
		report += f" (saldo {q['saldo_pe']} PE, {q['saldo_mo']} MO)"
	return {'avventura_id': avventura_id, 'evento_id': eid, 'tipo': row[0], 'descrizione': row[1],
			'cr': row[2], 'quantita': row[3], 'valore': row[4], 'stato': row[6],
			'duplicato': duplicato, 'pe_totali': dettagli['pe_totali'], 'mo_totali': dettagli['mo_totali'],
			'oggetto': dettagli.get('oggetto'), 'destinatario': dettagli.get('destinatario'),
			'quote': quote, 'report': report}


def salva_previsione(conn, avventura_id, evento, *, incontro_comparso=None):
	"""Registra solo l'evento; una ripetizione restituisce duplicato."""
	_testo(avventura_id, 'avventura_id')
	with _transazione(conn):
		creato = _registra(conn, avventura_id, evento, incontro_comparso)
		return _risultato(conn, avventura_id, evento['id'], not creato)


def conferma_comparsa(conn, avventura_id, evento):
	"""Segna un incontro previsto come comparso, senza applicare la ricompensa."""
	eid, _, _, cr, _, valore, pe, _, _ = _prepara(evento)
	with _transazione(conn):
		row = conn.execute("SELECT dettagli, cr FROM ricompense_avventura "
			"WHERE avventura_id = ? AND evento_id = ? AND tipo = 'mostro' AND stato = 'previsto'",
			(avventura_id, eid)).fetchone()
		if row is None:
			return False
		dati = json.loads(row[0])
		if dati.get('incontro_comparso') is True:
			return False
		dati['incontro_comparso'] = True
		if row[1] is None and cr is not None:
			dati['pe_totali'] = pe
		return conn.execute("UPDATE ricompense_avventura SET dettagli = ?, cr = COALESCE(cr, ?), "
			"valore = COALESCE(valore, ?) "
			"WHERE avventura_id = ? AND evento_id = ? AND stato = 'previsto' AND dettagli = ?",
			(json.dumps(dati, ensure_ascii=False), cr, valore, avventura_id, eid, row[0])).rowcount == 1


def _completa_previsione(row, evento):
	"""Convalida esclusivamente il completamento esplicito dei dati incerti."""
	tipo, descrizione, cr, quantita, valore, dettagli = row
	if valore is not None and (tipo != 'mostro' or cr is not None):
		return None
	campo = 'cr' if tipo == 'mostro' else 'valore'
	if not isinstance(evento, dict) or evento.get(campo) is None:
		raise ErroreRicompensa(f'Previsione incerta: {campo} ignoto, indicare un valore esplicito valido')
	if evento.get('tipo') != tipo or type(evento.get('quantita')) is not int or evento['quantita'] != quantita:
		raise ErroreRicompensa('Completamento incerto: tipo e quantita devono coincidere con la previsione')
	oggetti = json.loads(dettagli)['oggetti']
	base = {'id': evento['id'], 'tipo': tipo, 'descrizione': descrizione, 'quantita': quantita}
	if tipo == 'mostro':
		base['cr'] = evento['cr']
		if 'pe_gs_0' in evento:
			base['pe_gs_0'] = evento['pe_gs_0']
	else:
		base['valore'] = evento['valore']
		if tipo == 'tesoro':
			base['oggetti'] = oggetti
	if any(k not in base or base[k] != v for k, v in evento.items()):
		raise ErroreRicompensa('Completamento incerto: dati noti diversi dalla previsione')
	return _prepara(base)


def applica_evento(conn, avventura_id, evento_o_id, partecipanti=None, leader=None, bonus_mo=False, destinatario=None):
	"""Applica una previsione con il party corrente, o crea un evento inatteso."""
	_testo(avventura_id, 'avventura_id')
	eid = _testo(evento_o_id.get('id') if isinstance(evento_o_id, dict) else evento_o_id, 'id')
	with _transazione(conn):
		row = conn.execute('SELECT stato FROM ricompense_avventura WHERE avventura_id = ? AND evento_id = ?',
						   (avventura_id, eid)).fetchone()
		if row is None:
			if not isinstance(evento_o_id, dict):
				raise ErroreRicompensa('Evento previsto inesistente')
			_registra(conn, avventura_id, evento_o_id)
		cur = conn.execute("UPDATE ricompense_avventura SET stato = 'applicato' "
						   "WHERE avventura_id = ? AND evento_id = ? AND stato = 'previsto'",
						   (avventura_id, eid))
		if cur.rowcount == 0:
			return _risultato(conn, avventura_id, eid, True)
		row = conn.execute('''SELECT tipo, descrizione, cr, quantita, valore, dettagli FROM ricompense_avventura
			WHERE avventura_id = ? AND evento_id = ?''', (avventura_id, eid)).fetchone()
		completato = _completa_previsione(row, evento_o_id)
		if completato is not None:
			_, _, _, cr, _, valore, _, _, _ = completato
			conn.execute('UPDATE ricompense_avventura SET cr = ?, valore = ? WHERE avventura_id = ? AND evento_id = ?',
						 (cr, valore, avventura_id, eid))
		tipo, quantita = row[0], row[3]
		valore = completato[5] if completato is not None else row[4]
		dettagli = json.loads(row[5])
		oggetti = dettagli['oggetti']
		personaggi = _partecipanti(conn, partecipanti, leader, bonus_mo, tipo, oggetti)
		if tipo == 'oggetto':
			_testo(destinatario, 'destinatario')
			if destinatario not in [nome for _, nome in personaggi]:
				raise ErroreRicompensa('Destinatario oggetto non partecipante')
			oggetti = [{'nome': dettagli['oggetto'], 'destinatario': destinatario}]
		elif destinatario is not None:
			raise ErroreRicompensa('destinatario consentito solo per tipo oggetto')
		pe = valore * quantita if tipo == 'mostro' else valore if tipo == 'obiettivo' or bonus_mo else 0
		mo = valore if tipo == 'tesoro' else 0
		_intero(pe, 'PE totali')
		base_pe, resto_pe = divmod(pe, len(personaggi))
		base_mo, resto_mo = divmod(mo, len(personaggi))
		# Eventuali quote di previsioni della versione precedente non sono vincolanti.
		conn.execute('DELETE FROM quote_ricompense WHERE avventura_id = ? AND evento_id = ?', (avventura_id, eid))
		for pid, nome in personaggi:
			quota_pe = base_pe + (resto_pe if nome == leader else 0)
			quota_mo = base_mo + (resto_mo if nome == leader else 0)
			assegnati = [item['nome'] for item in oggetti if item['destinatario'] == nome]
			conn.execute('''INSERT INTO quote_ricompense
				(avventura_id, evento_id, personaggio_id, nome, pe, mo, oggetti)
				VALUES (?, ?, ?, ?, ?, ?, ?)''', (avventura_id, eid, pid, nome, quota_pe,
				quota_mo, json.dumps(assegnati, ensure_ascii=False)))
			cur = conn.execute('''UPDATE personaggi SET pe = pe + ?, mo = mo + ?
				WHERE id = ? AND pe IS NOT NULL AND mo IS NOT NULL AND pe >= 0 AND mo >= 0
				  AND pe <= ? AND mo <= ?''', (quota_pe, quota_mo, pid, _MAX - quota_pe, _MAX - quota_mo))
			if cur.rowcount != 1:
				raise ErroreRicompensa('Personaggio assente o saldi non validi')
			for oggetto in assegnati:
				conn.execute('INSERT INTO inventario (personaggio_id, oggetto) VALUES (?, ?)', (pid, oggetto))
		dettagli.update({'oggetti': oggetti, 'pe_totali': pe, 'mo_totali': mo, 'leader': leader,
					 'partecipanti': list(partecipanti), 'bonus_mo': bonus_mo})
		if tipo == 'oggetto':
			dettagli['destinatario'] = destinatario
		conn.execute('UPDATE ricompense_avventura SET dettagli = ? WHERE avventura_id = ? AND evento_id = ?',
					 (json.dumps(dettagli, ensure_ascii=False), avventura_id, eid))
		return _risultato(conn, avventura_id, eid, False)
