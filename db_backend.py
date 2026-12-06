import importlib
import re
import sqlite3
import threading
from contextlib import contextmanager
from typing import Any, Sequence, Union


class IntegrityError(Exception):
	pass


class DatabaseUnavailable(RuntimeError):
	"""Il database remoto non è raggiungibile o ha chiuso la connessione."""


class HybridRow(dict[str, Any]):
	def __init__(self, names: Sequence[str], values: Sequence[Any]):
		super().__init__(zip(names, values))
		self._values = values

	def __getitem__(self, key: Union[str, int]) -> Any:
		if isinstance(key, int):
			return self._values[key]
		return super().__getitem__(key)


class DatabaseCursor:
	def __init__(self, cursor, remote):
		self.cursor = cursor
		self.remote = remote
		self.lastrowid = None

	def _row(self, row):
		if row is None or not self.remote:
			return row
		names = [column[0] for column in self.cursor.description]
		return HybridRow(names, row)

	def fetchone(self) -> Any:
		return self._row(self.cursor.fetchone())

	def fetchall(self) -> list[Any]:
		rows = self.cursor.fetchall()
		if not self.remote or not rows:
			return rows
		names = [column[0] for column in self.cursor.description]
		return [HybridRow(names, row) for row in rows]

	def __getattr__(self, name):
		return getattr(self.cursor, name)


class DatabaseConnection:
	def __init__(self, location, timeout=10, check_same_thread=True):
		self.location = location
		self.remote = is_remote(location)
		self._lock = threading.RLock()
		self._raw: Any = None
		self._closed = False
		self._context_depth = 0
		if self.remote:
			try:
				psycopg = importlib.import_module("psycopg")
			except ImportError as exc:
				raise RuntimeError("Per DB_LOCATION remoto installa la dipendenza psycopg[binary].") from exc
			self._driver = psycopg
			self._timeout = timeout
			self._connect_remote()
			self._integrity_error = psycopg.IntegrityError
		else:
			# Python può restituire righe incoerenti quando più thread usano lo stesso statement in cache.
			options = {} if check_same_thread else {"cached_statements": 0}
			self._raw = sqlite3.connect(location, timeout=timeout, check_same_thread=check_same_thread, **options)
			self._raw.row_factory = sqlite3.Row
			self._raw.execute("PRAGMA foreign_keys = ON")
			self._integrity_error = sqlite3.IntegrityError

	def _connect_remote(self):
		try:
			self._raw = self._driver.connect(self.location, connect_timeout=self._timeout)
		except self._driver.OperationalError as exc:
			raise DatabaseUnavailable("Database temporaneamente non disponibile.") from exc

	def ensure_connection(self):
		"""Riapre una connessione guasta prima di una nuova operazione."""
		with self._lock:
			if self.remote and self._raw.closed:
				if self._closed or self._context_depth:
					raise DatabaseUnavailable("Connessione al database interrotta.")
				self._connect_remote()

	@contextmanager
	def _remote_operation(self):
		try:
			yield
		except (self._driver.OperationalError, self._driver.InterfaceError) as exc:
			if not self._raw.closed:
				raise
			raise DatabaseUnavailable("Connessione al database interrotta.") from exc

	@contextmanager
	def remote_transaction(self):
		"""Mantiene la stessa connessione per la transazione e gli eventuali savepoint."""
		with self._lock:
			self.ensure_connection()
			self._context_depth += 1
			try:
				with self._remote_operation(), self._raw.transaction():
					yield
			finally:
				self._context_depth -= 1

	def execute(self, sql, parameters=()):
		try:
			with self._lock:
				if not self.remote:
					return self._raw.execute(sql, parameters)
				self.ensure_connection()
				statement = self._translate(sql)
				with self._remote_operation():
					# Una lettura isolata non deve lasciare una transazione aperta fra richieste.
					isolated_read = (not self._context_depth and self._raw.info.transaction_status == 0
						and statement.upper().startswith("SELECT ")
						and not re.search(r"\bFOR\s+(?:UPDATE|SHARE|NO\s+KEY\s+UPDATE|KEY\s+SHARE)\b", statement, re.I))
					cursor = self._raw.cursor()
					try:
						cursor.execute(statement, parameters)
					except Exception:
						if isolated_read:
							self.rollback()
						raise
					if isolated_read:
						self._raw.commit()
					result = DatabaseCursor(cursor, remote=True)
					if cursor.description and cursor.description[0].name == "id" and statement.upper().startswith("INSERT"):
						result.lastrowid = cursor.fetchone()[0]
					return result
		except self._integrity_error as exc:
			raise IntegrityError(str(exc)) from exc

	def executemany(self, sql, parameters):
		try:
			with self._lock:
				if not self.remote:
					return self._raw.executemany(sql, parameters)
				self.ensure_connection()
				with self._remote_operation():
					cursor = self._raw.cursor()
					cursor.executemany(self._translate(sql), parameters)
					return DatabaseCursor(cursor, remote=True)
		except self._integrity_error as exc:
			raise IntegrityError(str(exc)) from exc

	def executescript(self, script):
		if not self.remote:
			return self._raw.executescript(script)
		result = None
		for statement in script.split(";"):
			if statement.strip():
				result = self.execute(statement)
		return result

	def table_columns(self, table_name):
		if not self.remote:
			return [row["name"] for row in self.execute(f"PRAGMA table_info({table_name})").fetchall()]
		rows = self.execute(
			"SELECT column_name AS name FROM information_schema.columns "
			"WHERE table_schema = current_schema() AND table_name = ? ORDER BY ordinal_position",
			(table_name,),
		).fetchall()
		return [row["name"] for row in rows]

	def _translate(self, sql):
		statement = sql.strip()
		if statement.upper().startswith("PRAGMA "):
			return "SELECT 1"
		statement = re.sub(r"\bINTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT\b", "BIGSERIAL PRIMARY KEY", statement, flags=re.IGNORECASE)
		statement = re.sub(r"\bINTEGER\b", "BIGINT", statement, flags=re.IGNORECASE)
		statement = re.sub(r"\bBLOB\b", "BYTEA", statement, flags=re.IGNORECASE)
		statement = re.sub(r"\bDATETIME\b", "TIMESTAMP", statement, flags=re.IGNORECASE)
		statement = re.sub(
			r"\b([A-Za-z_][\w.]*)\s*=\s*(\?|%s)\s+COLLATE\s+NOCASE\b",
			r"LOWER(\1) = LOWER(\2)",
			statement,
			flags=re.IGNORECASE,
		)
		statement = re.sub(r"\b(ORDER\s+BY\s+)([A-Za-z_][\w.]*)\s+COLLATE\s+NOCASE\b", r"\1LOWER(\2)", statement, flags=re.IGNORECASE)
		statement = re.sub(r"\s+COLLATE\s+NOCASE\b", "", statement, flags=re.IGNORECASE)
		statement = re.sub(r"\bINSERT\s+OR\s+IGNORE\s+INTO\b", "INSERT INTO", statement, flags=re.IGNORECASE)
		if re.search(r"\bINSERT\s+INTO\b", statement, flags=re.IGNORECASE) and "OR IGNORE" in sql.upper():
			statement += " ON CONFLICT DO NOTHING"
		if statement.upper().startswith("INSERT INTO") and re.search(r"\bINTO\s+(personaggi|web_users)\b", statement, flags=re.IGNORECASE) and "RETURNING" not in statement.upper():
			statement += " RETURNING id"
		statement = statement.replace("?", "%s")
		return statement

	def commit(self):
		with self._lock:
			if self.remote:
				with self._remote_operation():
					self._raw.commit()
			else:
				self._raw.commit()

	def rollback(self):
		with self._lock:
			if not self.remote or not self._raw.closed:
				self._raw.rollback()

	def close(self):
		with self._lock:
			self._closed = True
			self._raw.close()

	def __enter__(self):
		self._lock.acquire()
		try:
			if not self.remote:
				self._raw.__enter__()
			else:
				self.ensure_connection()
				self._context_depth += 1
			return self
		except Exception:
			self._lock.release()
			raise

	def __exit__(self, exc_type, exc_value, traceback):
		try:
			if not self.remote:
				return self._raw.__exit__(exc_type, exc_value, traceback)
			if exc_type is None:
				self.commit()
			else:
				self.rollback()
			return False
		finally:
			if self.remote:
				self._context_depth -= 1
			self._lock.release()


def is_remote(location):
	if not isinstance(location, str):
		return False
	normalized = location.strip(" \t\r\n\x00").translate({ord(char): None for char in "\t\r\n"})
	scheme, separator, _ = normalized.partition(":")
	return bool(separator) and scheme.casefold() in {"postgres", "postgresql"}


def connect(location, timeout=10, check_same_thread=True):
	return DatabaseConnection(location, timeout=timeout, check_same_thread=check_same_thread)
