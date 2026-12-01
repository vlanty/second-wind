"""Writes the universal data model to Postgres (`ModelWriter`, `IngestStore`).

Same rules as the BigQuery writer: one writer per user (rows are stamped with its user_id, rows
of another user are refused), keyed tables are upserted (loading the same data twice changes
nothing), a value missing from a re-read never erases a stored one, streams are replaced per
session. One `write()` is one transaction.
"""

from __future__ import annotations

import logging
from contextlib import nullcontext
from datetime import date

import psycopg
from psycopg.rows import DictRow
from psycopg.types.json import Jsonb

from secondwind.adapters.postgres import connect, ident
from secondwind.adapters.postgres.schema import TABLES, table_fields
from secondwind.adapters.rows import dedupe
from secondwind.core.observations import ModelBatch

logger = logging.getLogger(__name__)


def _use(conn: psycopg.Connection[DictRow] | None, url: str):
    """The caller's connection (its transaction goes on), or a new one closed at the end."""
    return nullcontext(conn) if conn is not None else connect(url)


class PostgresModelWriter:
    def __init__(self, url: str, schema: str, user_id: str) -> None:
        if not user_id:
            raise ValueError("user_id is required")
        self.url, self.s, self.user_id = url, ident(schema), user_id

    def _own(self, rows: list[dict]) -> list[dict]:
        if any(r.get("user_id") not in (None, self.user_id) for r in rows):
            raise ValueError(f"rows for another user passed to the writer of {self.user_id}")
        return [{**r, "user_id": self.user_id} for r in rows]

    @staticmethod
    def _values(table: str, rows: list[dict]) -> tuple[list[str], list[tuple]]:
        fields = table_fields(table)
        cols = [f["name"] for f in fields]
        json_cols = {f["name"] for f in fields if f["type"] == "JSON"}

        def value(c, v):
            return Jsonb(v) if c in json_cols and v is not None else v

        return cols, [tuple(value(c, r.get(c)) for c in cols) for r in rows]

    def upsert(self, table_name: str, rows: list[dict], conn: psycopg.Connection[DictRow] | None = None) -> int:
        if not rows:
            return 0
        key = TABLES[table_name]["key"]
        rows = dedupe(self._own(rows), key)
        cols, values = self._values(table_name, rows)
        # COALESCE: a re-read without a value (e.g. no new .FIT downloaded) never erases a stored one.
        update = ", ".join(f'"{c}" = COALESCE(EXCLUDED."{c}", t."{c}")' for c in cols if c not in key)
        sql = (f'INSERT INTO {self.s}.{ident(table_name)} AS t ({", ".join(f"{chr(34)}{c}{chr(34)}" for c in cols)}) '
               f'VALUES ({", ".join(["%s"] * len(cols))}) '
               f'ON CONFLICT ({", ".join(key)}) DO UPDATE SET {update}')
        with _use(conn, self.url) as c:
            c.cursor().executemany(sql, values)
        logger.info("PG %s: upserted %d rows", table_name, len(rows))
        return len(rows)

    def replace_streams(self, rows: list[dict], conn: psycopg.Connection[DictRow] | None = None) -> int:
        """Streams are large and re-derived from the file: replace them per session."""
        if not rows:
            return 0
        rows = self._own(rows)
        sessions = sorted({r["session_id"] for r in rows if r.get("session_id")})
        cols, values = self._values("streams", rows)
        with _use(conn, self.url) as c:
            c.execute(f"DELETE FROM {self.s}.streams WHERE user_id = %s AND session_id = ANY(%s)",
                      (self.user_id, sessions))
            c.cursor().executemany(
                f'INSERT INTO {self.s}.streams ({", ".join(cols)}) VALUES ({", ".join(["%s"] * len(cols))})', values)
        logger.info("PG streams: %d samples for %d sessions", len(rows), len(sessions))
        return len(rows)

    def write(self, batch: ModelBatch) -> dict[str, int]:
        with connect(self.url) as conn, conn.transaction():
            return {
                "sessions": self.upsert("sessions", batch.sessions, conn),
                "observations": self.upsert("observations", batch.observations, conn),
                "hr_zones": self.upsert("hr_zones", batch.hr_zones, conn),
                "streams": self.replace_streams(batch.streams, conn),
                "raw_payloads": self.upsert("raw_payloads", batch.raw_payloads, conn),
            }

    def stored_file_ids(self, source: str, start: str) -> set[str]:
        """Vendor ids of workouts whose file is already stored (skip re-downloading)."""
        with connect(self.url) as conn:
            rows = conn.execute(
                f"SELECT vendor_id FROM {self.s}.sessions WHERE user_id = %s AND source = %s AND kind = 'workout' "
                "AND local_date >= %s AND attrs ->> 'fit_ref' IS NOT NULL", (self.user_id, source, start)).fetchall()
        return {r["vendor_id"] for r in rows}


class PostgresIngestState:
    """Per-source sync cursor (one row per user and source)."""

    def __init__(self, url: str, schema: str, user_id: str) -> None:
        if not user_id:
            raise ValueError("user_id is required")
        self.url, self.s, self.user_id = url, ident(schema), user_id

    def cursor(self, source: str) -> date | None:
        with connect(self.url) as conn:
            row = conn.execute(f"SELECT cursor_date FROM {self.s}.ingest_state WHERE user_id = %s AND source = %s",
                               (self.user_id, source)).fetchone()
        return row["cursor_date"] if row else None

    def record(self, source: str, cursor: date | None, status: str, error: str | None = None) -> None:
        """status: ok | partial | failed. Cursor only moves on success; last_success_at drives bot warnings."""
        ok = status == "ok"
        with connect(self.url) as conn:
            conn.execute(
                f"""INSERT INTO {self.s}.ingest_state AS t
                      (user_id, source, cursor_date, last_run_at, last_success_at, last_status, last_error)
                    VALUES (%(uid)s, %(source)s, CASE WHEN %(ok)s THEN CAST(%(cursor)s AS date) END, now(),
                            CASE WHEN %(ok)s THEN now() END, %(status)s, %(error)s)
                    ON CONFLICT (user_id, source) DO UPDATE SET
                      cursor_date = CASE WHEN %(ok)s THEN CAST(%(cursor)s AS date) ELSE t.cursor_date END,
                      last_run_at = now(),
                      last_success_at = CASE WHEN %(ok)s THEN now() ELSE t.last_success_at END,
                      last_status = %(status)s, last_error = %(error)s""",
                {"uid": self.user_id, "source": source, "cursor": cursor, "ok": ok, "status": status,
                 "error": error})
