"""PLATFORM=gcp|vps picks the adapters; the VPS needs nothing from Google."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from secondwind.adapters.blob.local import LocalBucket
from secondwind.adapters.blob.raw_store import RawStore
from secondwind.adapters.platform import PLATFORMS, for_env
from secondwind.apps.bot.config import BotConfig, ConfigError

ROOT = Path(__file__).resolve().parent.parent
VPS = {"PLATFORM": "vps", "DATABASE_URL": "postgresql://sw:pw@db:5432/sw", "DATA_DIR": "/data",
       "DATA_SOURCES": "garmin"}


def test_platforms():
    assert PLATFORMS == ("gcp", "vps")
    assert for_env({}).name == "gcp"                       # existing installs set nothing
    assert for_env(VPS).name == "vps"
    with pytest.raises(ValueError):
        for_env({"PLATFORM": "aws"})


def test_vps_adapters():
    from secondwind.adapters.postgres.reader import PostgresReader
    from secondwind.adapters.postgres.state import PostgresStore
    from secondwind.adapters.postgres.writer import PostgresIngestState, PostgresModelWriter
    p = for_env(VPS)
    assert isinstance(p.reader("u-1"), PostgresReader) and isinstance(p.state_store(), PostgresStore)
    w = p.model_writer("u-1")
    assert isinstance(w, PostgresModelWriter) and isinstance(p.ingest_state(w, "u-1"), PostgresIngestState)
    bucket = p.raw_bucket()
    assert isinstance(bucket, LocalBucket) and bucket.root == Path("/data/raw")


def test_vps_needs_a_database():
    with pytest.raises(ValueError, match="DATABASE_URL"):
        for_env({"PLATFORM": "vps"}).reader("u-1")


def test_gcp_adapters(monkeypatch):
    made = []

    def fake(name):
        return lambda *a, **k: made.append((name, a)) or name

    monkeypatch.setattr("secondwind.adapters.warehouse.bigquery_reader.BigQueryReader", fake("reader"))
    monkeypatch.setattr("secondwind.adapters.state.firestore.FirestoreStore", fake("state"))
    p = for_env({"GCP_PROJECT": "p", "BQ_DATASET": "d"})
    assert p.reader("u-1") == "reader" and p.state_store() == "state"
    assert made == [("reader", ("p", "d", "u-1")), ("state", ("p",))]
    assert p.raw_bucket() is None                          # RAW_BUCKET not set


def test_the_vps_programs_load_nothing_from_google():
    code = (
        "import json, os, sys\n"
        "os.environ.update(" + repr({**VPS, "TELEGRAM_BOT_TOKEN": "1:x", "OWNER_USER_ID": "u-1"}) + ")\n"
        "import secondwind.apps.bot.handlers, secondwind.apps.collector.main\n"
        "from secondwind.adapters.platform import for_env\n"
        "p = for_env(os.environ)\n"
        "p.reader('u-1'); p.state_store(); w = p.model_writer('u-1'); p.ingest_state(w, 'u-1'); p.raw_bucket()\n"
        "print(json.dumps(sorted(m for m in sys.modules if m.startswith('google.cloud'))))\n")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert json.loads(out.stdout.strip().splitlines()[-1]) == []


# ── bot settings ──────────────────────────────────────────────────────────────
BOT = {"TELEGRAM_BOT_TOKEN": "1:x", "TELEGRAM_CHAT_ID": "42", "OWNER_USER_ID": "u-1"}


def test_vps_bot_settings_need_a_database_not_a_google_project():
    c = BotConfig.from_env({**BOT, **VPS})
    assert c.platform == "vps" and c.database_url.get_secret_value().startswith("postgresql://")
    with pytest.raises(ConfigError) as e:
        BotConfig.from_env({**BOT, "PLATFORM": "vps"})
    assert "DATABASE_URL" in str(e.value) and "GCP_PROJECT" not in str(e.value)
    assert "pw" not in str(e.value)


def test_gcp_bot_settings_unchanged():
    with pytest.raises(ConfigError) as e:
        BotConfig.from_env(BOT)
    assert "GCP_PROJECT" in str(e.value) and "BQ_DATASET" in str(e.value)
    assert BotConfig.from_env({**BOT, "GCP_PROJECT": "p", "BQ_DATASET": "d"}).platform == "gcp"


def test_database_password_never_reaches_the_logs(monkeypatch):
    from secondwind.apps.bot import log_safety
    monkeypatch.setenv("DATABASE_URL", "postgresql://sw:s3cret-Passw0rd@db:5432/sw")
    text = log_safety.redact("connection to postgresql://sw:s3cret-Passw0rd@db:5432/sw failed")
    assert "s3cret-Passw0rd" not in text
    # even a URL that is not the configured one
    assert "other-pass" not in log_safety.redact("postgresql://u:other-pass@h/db")


# ── files on disk ─────────────────────────────────────────────────────────────
def test_raw_files_on_disk(tmp_path):
    store = RawStore(LocalBucket(tmp_path / "raw"), "u-1", "garmin", "run-1")
    ref = store.put_bytes("fit/101.fit", b"FIT", "application/octet-stream", "fit", "2026-11-30")
    path = tmp_path / "raw" / "users" / "u-1" / "fit" / "101.fit"
    assert path.read_bytes() == b"FIT"
    assert ref == path.as_uri() and ref.startswith("file:///")
    store.put_json("activities/2026-11-30.json", {"a": 1}, "activities", "2026-11-30")
    rows = store.drain()
    assert [r["object_path"] for r in rows] == [ref, (tmp_path / "raw/users/u-1/activities/2026-11-30.json").as_uri()]
    assert rows[0]["bytes"] == 3 and rows[0]["user_id"] == "u-1"


def test_raw_files_stay_inside_the_folder(tmp_path):
    bucket = LocalBucket(tmp_path / "raw")
    with pytest.raises(ValueError):
        bucket.blob("users/u-1/../../../etc/passwd").upload_from_string(b"x", content_type="text/plain")
    with pytest.raises(ValueError):
        bucket.blob("/etc/passwd").upload_from_string(b"x", content_type="text/plain")
