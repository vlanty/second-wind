"""Nightly copies of the database and the /backup command. Written before the code."""

import asyncio
import gzip
import os
import stat
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from secondwind.apps.backup import main as backup

NOW = datetime(2026, 12, 1, 3, 5, tzinfo=timezone.utc)
URL = "postgresql://sw:s3cret-Passw0rd@db:5432/sw"


class Dump:
    """Stands in for pg_dump: records what it was asked and writes `payload` to its output."""

    def __init__(self, payload=b"-- dump\nSELECT 1;\n", code=0):
        self.calls, self.payload, self.code = [], payload, code

    def __call__(self, argv, env, out):
        self.calls.append((list(argv), dict(env)))
        out.write(self.payload)
        return self.code


def run(tmp_path, dump=None, now=NOW):
    dump = dump or Dump()
    made = backup.run_once({"DATABASE_URL": URL, "BACKUP_DIR": str(tmp_path)}, dump, now)
    return dump, made


def test_one_full_and_one_light_copy_per_day(tmp_path):
    _, made = run(tmp_path)
    assert sorted(p.name for p in made) == ["full-2026-12-01.sql.gz", "light-2026-12-01.sql.gz"]
    assert gzip.decompress((tmp_path / "full-2026-12-01.sql.gz").read_bytes()) == b"-- dump\nSELECT 1;\n"


def test_the_light_copy_leaves_out_the_big_derived_table(tmp_path):
    dump, _ = run(tmp_path)
    full, light = (c[0] for c in dump.calls)
    assert not any("exclude-table-data" in a for a in full)
    assert any(a.startswith("--exclude-table-data=") and a.endswith("streams") for a in light)
    for argv in (full, light):
        assert argv[0] == "pg_dump" and "--no-owner" in argv


def test_the_password_never_goes_on_a_command_line(tmp_path):
    dump, _ = run(tmp_path)
    for argv, env in dump.calls:
        assert "s3cret-Passw0rd" not in " ".join(argv)
        assert env["PGPASSWORD"] == "s3cret-Passw0rd" and env["PGHOST"] == "db" and env["PGUSER"] == "sw"
        assert env["PGDATABASE"] == "sw" and env["PGPORT"] == "5432"


def test_copies_are_private_and_written_whole_or_not_at_all(tmp_path):
    run(tmp_path)
    assert stat.S_IMODE(os.stat(tmp_path).st_mode) == 0o700
    for p in tmp_path.iterdir():
        assert stat.S_IMODE(p.stat().st_mode) == 0o600
    assert not [p for p in tmp_path.iterdir() if p.name.startswith(".") or p.suffix == ".part"]


def test_a_failed_dump_keeps_the_old_copies_and_leaves_no_half_file(tmp_path):
    run(tmp_path, now=NOW - timedelta(days=1))
    before = sorted(p.name for p in tmp_path.iterdir())
    with pytest.raises(backup.BackupError):
        run(tmp_path, Dump(payload=b"partial", code=1))
    assert sorted(p.name for p in tmp_path.iterdir()) == before
    assert (tmp_path / "full-2026-11-30.sql.gz").read_bytes()


def test_the_same_day_twice_replaces_that_days_copy(tmp_path):
    run(tmp_path, Dump(payload=b"first"))
    run(tmp_path, Dump(payload=b"second"))
    assert gzip.decompress((tmp_path / "full-2026-12-01.sql.gz").read_bytes()) == b"second"
    assert len(list(tmp_path.iterdir())) == 2


def test_the_last_seven_of_each_kind_are_kept(tmp_path):
    for d in range(10):
        run(tmp_path, now=NOW - timedelta(days=9 - d))
    names = sorted(p.name for p in tmp_path.iterdir())
    assert len(names) == 14
    assert names[0] == "full-2026-11-25.sql.gz" and names[-1] == "light-2026-12-01.sql.gz"


def test_other_files_in_the_folder_are_never_deleted(tmp_path):
    (tmp_path / "notes.txt").write_text("mine")
    (tmp_path / "full-2020-01-01.sql.gz.bak").write_text("mine too")
    for d in range(9):
        run(tmp_path, now=NOW - timedelta(days=d))
    assert (tmp_path / "notes.txt").read_text() == "mine"
    assert (tmp_path / "full-2020-01-01.sql.gz.bak").exists()


def test_latest_light_copy(tmp_path):
    assert backup.latest_light(tmp_path) is None
    assert backup.latest_light(tmp_path / "nope") is None
    for d in (3, 1, 2):
        run(tmp_path, now=NOW - timedelta(days=d))
    assert backup.latest_light(tmp_path).name == "light-2026-11-30.sql.gz"      # by date, not by write order


# ── when it runs ─────────────────────────────────────────────────────────────
def test_due_after_the_backup_hour_when_todays_copy_is_missing(tmp_path):
    assert backup.due(tmp_path, datetime(2026, 12, 1, 2, 59, tzinfo=timezone.utc), hour=3) is False   # too early
    assert backup.due(tmp_path, datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc), hour=3) is True
    run(tmp_path)
    assert backup.due(tmp_path, datetime(2026, 12, 1, 15, tzinfo=timezone.utc), hour=3) is False      # done today
    assert backup.due(tmp_path, datetime(2026, 12, 2, 3, 1, tzinfo=timezone.utc), hour=3) is True


def test_a_server_that_was_off_at_night_makes_the_copy_when_it_is_back(tmp_path):
    assert backup.due(tmp_path, datetime(2026, 12, 1, 17, tzinfo=timezone.utc), hour=3) is True


def test_the_hour_comes_from_the_environment():
    assert backup.backup_hour({}) == 3 and backup.backup_hour({"BACKUP_HOUR": "5"}) == 5
    for bad in ("24", "-1", "noon", ""):
        if bad == "":
            assert backup.backup_hour({"BACKUP_HOUR": bad}) == 3
        else:
            with pytest.raises(ValueError, match="BACKUP_HOUR"):
                backup.backup_hour({"BACKUP_HOUR": bad})


# ── /backup in the bot ───────────────────────────────────────────────────────
@pytest.fixture
def bot_env(monkeypatch, tmp_path):
    os.environ.setdefault("TELEGRAM_BOT_TOKEN", "123456:test-token-not-real")
    from secondwind.apps.bot import handlers
    for k, v in {"OWNER_USER_ID": "u-1", "TELEGRAM_CHAT_ID": "42", "BOT_LANGUAGE": "en", "PLATFORM": "vps",
                 "BACKUP_DIR": str(tmp_path), "DATA_SOURCES": "garmin"}.items():
        monkeypatch.setenv(k, v)
    from secondwind.adapters.state.memory import MemoryStore
    store = MemoryStore()
    monkeypatch.setattr(handlers, "_store", lambda: store)
    return handlers


class Msg:
    def __init__(self):
        self.text, self.sent, self.docs = "", [], []

    async def reply_text(self, text, **kw):
        self.sent.append(text)

    async def reply_document(self, document, **kw):
        self.docs.append((getattr(document, "filename", None), document.input_file_content, kw.get("caption")))


class Upd:
    effective_user = None
    callback_query = None

    def __init__(self, chat=42):
        self.message = self.effective_message = Msg()
        self.effective_chat = type("C", (), {"id": chat})()


def send(handlers):
    u = Upd()
    asyncio.run(handlers.COMMANDS["backup"](u, None))
    return u.message


def test_backup_sends_the_latest_light_copy_as_a_file(bot_env, tmp_path):
    run(tmp_path, Dump(payload=b"old"), now=NOW - timedelta(days=1))
    run(tmp_path, Dump(payload=b"newest"))
    msg = send(bot_env)
    assert len(msg.docs) == 1
    name, content, caption = msg.docs[0]
    assert name == "light-2026-12-01.sql.gz" and gzip.decompress(content) == b"newest"
    assert "workout files" in caption.lower() or "streams" in caption.lower()      # says what is NOT in it


def test_backup_with_no_copy_yet_says_so(bot_env):
    msg = send(bot_env)
    assert msg.docs == [] and len(msg.sent) == 1


def test_backup_too_big_for_telegram_is_not_sent_and_says_where_it_is(bot_env, tmp_path, monkeypatch):
    run(tmp_path, Dump(payload=b"x"))
    monkeypatch.setattr(bot_env, "TELEGRAM_FILE_LIMIT", 10)
    msg = send(bot_env)
    assert msg.docs == [] and "light-2026-12-01.sql.gz" in msg.sent[0]


def test_backup_from_another_chat_is_refused(bot_env, tmp_path):
    run(tmp_path)
    u = Upd(chat=999)
    asyncio.run(bot_env.COMMANDS["backup"](u, None))
    assert u.message.docs == [] and u.message.sent == []


def test_backup_on_an_install_without_copies_folder(bot_env, monkeypatch):
    monkeypatch.delenv("BACKUP_DIR")
    msg = send(bot_env)
    assert msg.docs == [] and len(msg.sent) == 1


def test_the_menu_lists_backup_only_on_a_vps(bot_env, monkeypatch):
    assert "backup" in bot_env.menu_commands()
    monkeypatch.setenv("PLATFORM", "gcp")
    assert "backup" not in bot_env.menu_commands()
    assert "today" in bot_env.menu_commands()


def test_every_command_is_described_in_both_languages():
    from secondwind.core import i18n
    assert i18n._LOCALES["en"]["cmd.backup"] and i18n._LOCALES["ru"]["cmd.backup"]
