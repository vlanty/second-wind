"""Writes to Postgres: idempotent, one user per writer, nothing stored is erased by a re-read."""

from __future__ import annotations

from datetime import datetime, timezone

import psycopg
import pytest

from pg_athlete import SOURCES, batch, day
from secondwind.adapters.postgres.schema import migrate
from secondwind.adapters.postgres.writer import PostgresIngestState, PostgresModelWriter
from secondwind.core.observations import ModelBatch


@pytest.fixture
def db(pg_url, pg_schema):
    migrate(pg_url, pg_schema, SOURCES)
    return pg_url, pg_schema


def _count(db, table: str) -> int:
    url, s = db
    with psycopg.connect(url) as conn:
        return conn.execute(f'SELECT count(*) FROM "{s}"."{table}"').fetchone()[0]


def _one(db, sql: str, *params):
    url, s = db
    with psycopg.connect(url) as conn:
        return conn.execute(sql.replace("{s}", f'"{s}"'), params).fetchone()


def test_writing_the_same_batch_twice_keeps_one_copy(db):
    w = PostgresModelWriter(*db, "u-1")
    first = w.write(batch())
    counts = {t: _count(db, t) for t in ("observations", "sessions", "hr_zones")}
    second = w.write(batch())
    assert first == second and first["observations"] > 0
    assert {t: _count(db, t) for t in counts} == counts


def test_a_re_read_without_a_value_never_erases_a_stored_one(db):
    """The fit_ref bug of 2026-11-25: a later read without the file must keep the pointer."""
    w = PostgresModelWriter(*db, "u-1")
    w.write(batch())
    again = batch()
    for s in again.sessions:
        s["attrs"] = None
        s["name"] = None
    w.write(again)
    attrs, name = _one(db, "SELECT attrs, name FROM {s}.sessions WHERE session_id = 'garmin:workout:101'")
    assert attrs == {"fit_ref": "file:///data/raw/users/u-1/garmin/fit/101.fit"} and name == "Morning run"


def test_a_new_value_replaces_the_old_one(db):
    w = PostgresModelWriter(*db, "u-1")
    w.write(batch())
    again = batch()
    for s in again.sessions:
        if s["session_id"] == "garmin:workout:101":
            s["name"] = "Renamed"
    w.write(again)
    assert _one(db, "SELECT name FROM {s}.sessions WHERE session_id = 'garmin:workout:101'")[0] == "Renamed"


def test_writer_stamps_its_user_and_refuses_other_users_rows(db):
    w = PostgresModelWriter(*db, "u-1")
    b = batch()
    for o in b.observations:
        o.pop("user_id")
    w.write(b)
    assert _one(db, "SELECT count(DISTINCT user_id), min(user_id) FROM {s}.observations") == (1, "u-1")
    with pytest.raises(ValueError):
        w.write(batch("u-2"))
    with pytest.raises(ValueError):
        PostgresModelWriter(*db, "")


def test_duplicate_keys_inside_one_batch_last_wins(db):
    w = PostgresModelWriter(*db, "u-1")
    b = batch()
    copy = dict(b.sessions[0], name="Last")
    b.sessions.append(copy)
    w.write(b)
    assert _one(db, "SELECT name FROM {s}.sessions WHERE session_id = %s", copy["session_id"])[0] == "Last"


def test_streams_are_replaced_per_session(db):
    w = PostgresModelWriter(*db, "u-1")
    ts = datetime(2026, 1, 1, tzinfo=timezone.utc).isoformat()
    row = {"user_id": "u-1", "session_id": "garmin:workout:101", "source": "garmin", "ts": ts, "hr": 140,
           "rr_ms": [400, 410], "extra": {"x": 1}}
    w.write(ModelBatch(streams=[row, dict(row, hr=141)]))
    w.write(ModelBatch(streams=[dict(row, hr=150)]))
    assert _one(db, "SELECT count(*), max(hr), max(rr_ms) FROM {s}.streams") == (1, 150, [400, 410])


def test_stored_file_ids(db):
    w = PostgresModelWriter(*db, "u-1")
    w.write(batch())
    assert w.stored_file_ids("garmin", day(30).isoformat()) == {"101"}      # only the run has a file
    assert w.stored_file_ids("garmin", day(0).isoformat()) == set()
    assert PostgresModelWriter(*db, "u-2").stored_file_ids("garmin", day(30).isoformat()) == set()


def test_raw_payload_index(db):
    w = PostgresModelWriter(*db, "u-1")
    row = {"user_id": "u-1", "source": "garmin", "endpoint": "activities", "window_start": "2026-01-01",
           "window_end": "2026-01-01", "object_path": "file:///data/raw/users/u-1/garmin/a.json",
           "sha256": "ab", "bytes": 10, "fetched_at": datetime.now(timezone.utc).isoformat()}
    w.write(ModelBatch(raw_payloads=[row]))
    w.write(ModelBatch(raw_payloads=[dict(row, bytes=11)]))
    assert _one(db, "SELECT count(*), max(bytes) FROM {s}.raw_payloads") == (1, 11)


def test_ingest_state_cursor_moves_only_on_success(db):
    st = PostgresIngestState(*db, "u-1")
    assert st.cursor("garmin") is None
    st.record("garmin", day(3), "ok")
    st.record("garmin", day(1), "failed", "boom")
    assert st.cursor("garmin") == day(3)
    status, error, ok_at, run_at = _one(
        db, "SELECT last_status, last_error, last_success_at, last_run_at FROM {s}.ingest_state "
            "WHERE user_id = 'u-1' AND source = 'garmin'")
    assert (status, error) == ("failed", "boom") and ok_at is not None and run_at >= ok_at
    st.record("garmin", day(0), "ok")
    assert st.cursor("garmin") == day(0)
    assert PostgresIngestState(*db, "u-2").cursor("garmin") is None
    with pytest.raises(ValueError):
        PostgresIngestState(*db, "")
