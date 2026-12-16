"""Persistenza dei personaggi Ironsworn, indipendente dalla tabella `personaggi` di D&D."""

from __future__ import annotations

import json
from contextlib import nullcontext
from typing import Optional


class IronswornDatabase:
    """Tabella `personaggi_ironsworn`; usa la connessione db_backend (SQLite o PostgreSQL)."""

    def __init__(self, conn):
        self.conn = conn
        with self.conn:
            self.conn.execute("""
                CREATE TABLE IF NOT EXISTS personaggi_ironsworn (
                    nome_chiave TEXT PRIMARY KEY,
                    nome TEXT NOT NULL,
                    proprietario_id INTEGER NOT NULL,
                    dati TEXT NOT NULL
                )
            """)

    @staticmethod
    def _chiave(nome: str) -> str:
        return nome.strip().casefold()

    def esiste(self, nome: str) -> bool:
        riga = self.conn.execute(
            "SELECT 1 FROM personaggi_ironsworn WHERE nome_chiave = ?", (self._chiave(nome),)
        ).fetchone()
        return riga is not None

    def crea(self, pg: dict, proprietario_id: int) -> None:
        """Inserisce un nuovo personaggio; solleva ValueError se il nome è già usato."""
        if self.esiste(pg["nome"]):
            raise ValueError("Esiste già un personaggio Ironsworn con questo nome.")
        with self.conn:
            self.conn.execute(
                "INSERT INTO personaggi_ironsworn (nome_chiave, nome, proprietario_id, dati) VALUES (?, ?, ?, ?)",
                (self._chiave(pg["nome"]), pg["nome"], int(proprietario_id), json.dumps(pg, ensure_ascii=False)),
            )

    def salva(self, pg: dict, *, commit=True) -> None:
        with self.conn if commit else nullcontext():
            self.conn.execute(
                "UPDATE personaggi_ironsworn SET dati = ? WHERE nome_chiave = ?",
                (json.dumps(pg, ensure_ascii=False), self._chiave(pg["nome"])),
            )

    def carica(self, nome: str) -> Optional[dict]:
        riga = self.conn.execute(
            "SELECT dati FROM personaggi_ironsworn WHERE nome_chiave = ?", (self._chiave(nome),)
        ).fetchone()
        return json.loads(riga["dati"]) if riga else None

    def proprietario(self, nome: str) -> Optional[int]:
        riga = self.conn.execute(
            "SELECT proprietario_id FROM personaggi_ironsworn WHERE nome_chiave = ?", (self._chiave(nome),)
        ).fetchone()
        return int(riga["proprietario_id"]) if riga else None

    def elenca(self, proprietario_id: Optional[int] = None) -> list[dict]:
        if proprietario_id is None:
            righe = self.conn.execute("SELECT dati FROM personaggi_ironsworn ORDER BY nome_chiave").fetchall()
        else:
            righe = self.conn.execute(
                "SELECT dati FROM personaggi_ironsworn WHERE proprietario_id = ? ORDER BY nome_chiave",
                (int(proprietario_id),),
            ).fetchall()
        return [json.loads(r["dati"]) for r in righe]

    def schede_per_stato(self, proprietario_id, nomi):
        chiavi = tuple(sorted({self._chiave(nome) for nome in nomi}))
        marks = ", ".join("?" for _ in chiavi) if chiavi else "NULL"
        rows = self.conn.execute(f"""
            SELECT nome_chiave, proprietario_id, dati
            FROM personaggi_ironsworn
            WHERE proprietario_id = ? OR nome_chiave IN ({marks})
            ORDER BY nome_chiave
        """, (proprietario_id, *chiavi)).fetchall()
        return {r["nome_chiave"]: (json.loads(r["dati"]), int(r["proprietario_id"])) for r in rows}

    def elimina(self, nome: str) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM personaggi_ironsworn WHERE nome_chiave = ?", (self._chiave(nome),))
