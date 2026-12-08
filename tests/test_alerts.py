"""Messages the bot sends by itself on a VPS: sync problems, a rejected key, a full disk, a database
that does not answer, and the result of a night update. Written before the code."""

import asyncio
import json
import re
from datetime import datetime, timedelta, timezone

import pytest

from secondwind.adapters.state.memory import MemoryStore
from secondwind.apps.bot.alerts import AlertRunner
from secondwind.core import alerts, i18n

NOW = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)


def row(source="garmin", ok_ago=2, status="ok", error=None):
    return {"source": source, "cursor_date": NOW.date(), "last_status": status, "last_error": error,
            "last_success_at": None if ok_ago is None else NOW - timedelta(hours=ok_ago)}


def check(rows, sent=None, **kw):
    args = dict(enabled=["garmin"], now=NOW, disk_free=0.5, db_ok=True, sent=sent or {}, lang="en")
    return alerts.check(rows, **{**args, **kw})


def kinds(result):
    return [a.kind for a in result.alerts]


# ── what raises an alert ─────────────────────────────────────────────────────
def test_healthy_install_is_quiet():
    assert check([row()]).alerts == []


def test_failing_sync_alerts_after_two_missed_cycles_not_after_one():
    assert check([row(ok_ago=5, status="failed", error="boom")]).alerts == []
    assert kinds(check([row(ok_ago=10, status="failed", error="boom")])) == ["sync:garmin"]
    assert kinds(check([row(ok_ago=10, status="partial", error="x")])) == ["sync:garmin"]
    assert kinds(check([row(ok_ago=None, status="failed", error="boom")])) == ["sync:garmin"]


def test_a_collector_that_stopped_running_is_stale_after_26_hours():
    assert check([row(ok_ago=25)]).alerts == []
    assert kinds(check([row(ok_ago=27)])) == ["stale:garmin"]
    assert kinds(check([], enabled=["garmin"])) == ["stale:garmin"]            # never synced


def test_a_failing_source_gets_one_alert_not_two():
    assert kinds(check([row(ok_ago=30, status="failed", error="boom")])) == ["sync:garmin"]


def test_a_rejected_key_says_so_and_replaces_the_sync_alert():
    r = check([row(ok_ago=30, status="failed", error="auth: the access key was rejected (HTTP 403)")])
    assert kinds(r) == ["key:garmin"]
    assert "garmin" in r.alerts[0].text and "key" in r.alerts[0].text.lower()
    assert "403" not in r.alerts[0].text                     # no raw error text goes into a chat message


def test_a_key_alert_does_not_wait_for_two_cycles():
    assert kinds(check([row(ok_ago=1, status="failed", error="auth: rejected")])) == ["key:garmin"]


def test_full_disk_and_unreachable_database():
    assert kinds(check([row()], disk_free=0.09)) == ["disk"]
    assert check([row()], disk_free=0.10).alerts == [] and check([row()], disk_free=None).alerts == []
    assert kinds(check([], db_ok=False)) == ["db"]            # no other alert from data that could not be read


def test_only_enabled_sources_are_checked():
    assert check([row("amazfit", ok_ago=40)], enabled=["garmin"]).alerts[0].kind == "stale:garmin"
    assert check([row(), row("amazfit", ok_ago=40)], enabled=["garmin"]).alerts == []


# ── not more than once a day, again after it cleared ─────────────────────────
def test_the_same_alert_is_not_repeated_within_a_day():
    bad = [row(ok_ago=30, status="failed", error="boom")]
    first = check(bad)
    assert kinds(first) == ["sync:garmin"] and "sync:garmin" in first.sent
    assert check(bad, sent=first.sent).alerts == []
    later = check(bad, sent=first.sent, now=NOW + timedelta(hours=25))
    assert kinds(later) == ["sync:garmin"]


def test_when_the_problem_clears_the_next_one_is_reported_at_once():
    bad = [row(ok_ago=30, status="failed", error="boom")]
    first = check(bad)
    cleared = check([row()], sent=first.sent)
    assert cleared.alerts == [] and "sync:garmin" not in cleared.sent
    again = check(bad, sent=cleared.sent, now=NOW + timedelta(hours=1))
    assert kinds(again) == ["sync:garmin"]


def test_texts_are_in_the_users_language():
    en = check([row(ok_ago=30, status="failed", error="x")], lang="en").alerts[0].text
    ru = check([row(ok_ago=30, status="failed", error="x")], lang="ru").alerts[0].text
    assert en != ru and re.search("[а-яё]", ru) and not re.search("[а-яё]", en)


def test_every_alert_text_exists_in_both_languages_with_the_same_fields():
    keys = [k for k in i18n._LOCALES["en"] if k.startswith(("alert.", "backup."))]
    assert len(keys) >= 8
    for key in keys:
        fields = {lang: set(re.findall(r"{(\w+)", i18n._LOCALES[lang][key])) for lang in ("en", "ru")}
        assert fields["en"] == fields["ru"], key


# ── the runner that sends them ───────────────────────────────────────────────
class Bot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text, **kw):
        self.sent.append((chat_id, text))


class Reader:
    def __init__(self, rows=None, fail=False):
        self.rows, self.fail = rows if rows is not None else [row()], fail

    def get_source_status(self):
        if self.fail:
            raise RuntimeError("could not connect to server")
        return self.rows


@pytest.fixture
def make(tmp_path):
    def build(rows=None, fail=False, store=None, disk=0.5):
        bot, store = Bot(), store or MemoryStore()
        reader = Reader(rows, fail)
        runner = AlertRunner(bot=bot, store=store, reader=lambda: reader, user_id="u-1", chat_id=42,
                             sources=["garmin"], notice_dir=tmp_path / "state", lang="en", disk_free=lambda: disk)
        return runner, bot, store
    return build


def tick(runner, now=NOW):
    return asyncio.run(runner.tick(now))


def test_a_problem_is_sent_to_the_owner_once(make):
    runner, bot, _ = make(rows=[row(ok_ago=30, status="failed", error="boom")])
    tick(runner)
    tick(runner, NOW + timedelta(hours=1))
    assert [c for c, _ in bot.sent] == [42] and len(bot.sent) == 1


def test_what_was_sent_survives_a_restart_of_the_bot(make):
    rows = [row(ok_ago=30, status="failed", error="boom")]
    runner, bot, store = make(rows=rows)
    tick(runner)
    again, bot2, _ = make(rows=rows, store=store)           # a new process, the same stored state
    tick(again, NOW + timedelta(hours=2))
    assert len(bot.sent) == 1 and bot2.sent == []
    assert "alerts" in store.get_user("u-1")["settings"]


def test_the_settings_screen_ignores_the_stored_alert_memory():
    from secondwind.apps.bot.user_ui import render_settings
    text, _ = render_settings("en", {"alerts": {"disk": NOW.isoformat()}, "mode": "normal"}, {})
    assert "alerts" not in text


def test_an_unreachable_database_is_reported_once_even_though_nothing_can_be_stored(make):
    runner, bot, store = make(fail=True)
    store.update_settings = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("db down"))
    tick(runner)
    tick(runner, NOW + timedelta(hours=1))
    assert len(bot.sent) == 1 and "database" in bot.sent[0][1].lower()
    tick(runner, NOW + timedelta(hours=26))
    assert len(bot.sent) == 2


def test_a_failed_telegram_send_is_retried_next_time_not_lost(make):
    runner, bot, _ = make(rows=[row(ok_ago=30, status="failed", error="boom")])
    original = bot.send_message

    async def broken(chat_id, text, **kw):
        raise OSError("network")

    bot.send_message = broken
    tick(runner)
    bot.send_message = original
    tick(runner, NOW + timedelta(minutes=5))
    assert len(bot.sent) == 1


def test_the_disk_is_checked(make):
    runner, bot, _ = make(disk=0.05)
    tick(runner)
    assert len(bot.sent) == 1 and "disk" in bot.sent[0][1].lower()


# ── the night updater leaves a note, the bot passes it on ────────────────────
# The bot mounts the notes read-only: it never deletes one, it remembers the id of the last one it passed on.
def _notice(tmp_path, body):
    d = tmp_path / "state"
    d.mkdir(exist_ok=True)
    (d / "notice.json").write_text(body if isinstance(body, str) else json.dumps(body))
    return d / "notice.json"


def test_update_results_are_passed_on_once_and_the_note_is_left_alone(make, tmp_path):
    runner, bot, _ = make()
    path = _notice(tmp_path, {"kind": "updated", "version": "v1.2.0", "id": "n1"})
    tick(runner)
    tick(runner, NOW + timedelta(hours=1))
    assert len(bot.sent) == 1 and "v1.2.0" in bot.sent[0][1] and path.exists()
    _notice(tmp_path, {"kind": "rolled_back", "version": "v1.3.0", "id": "n2"})
    tick(runner, NOW + timedelta(hours=2))
    assert len(bot.sent) == 2 and "v1.3.0" in bot.sent[1][1] and "previous" in bot.sent[1][1].lower()


def test_a_passed_on_note_is_not_repeated_after_a_restart(make, tmp_path):
    runner, bot, store = make()
    _notice(tmp_path, {"kind": "updated", "version": "v1.2.0", "id": "n1"})
    tick(runner)
    again, bot2, _ = make(store=store)
    tick(again, NOW + timedelta(hours=1))
    assert len(bot.sent) == 1 and bot2.sent == []


def test_a_note_of_an_older_updater_without_an_id_is_passed_on_once(make, tmp_path):
    runner, bot, _ = make()
    _notice(tmp_path, {"kind": "updated", "version": "v1.2.0"})
    tick(runner)
    tick(runner, NOW + timedelta(hours=1))
    assert len(bot.sent) == 1


def test_a_failed_send_of_a_note_is_tried_again(make, tmp_path):
    runner, bot, _ = make()
    _notice(tmp_path, {"kind": "updated", "version": "v1.2.0", "id": "n1"})
    original = bot.send_message

    async def broken(chat_id, text, **kw):
        raise OSError("network")

    bot.send_message = broken
    tick(runner)
    bot.send_message = original
    tick(runner, NOW + timedelta(minutes=5))
    assert len(bot.sent) == 1


@pytest.mark.parametrize("body", ["not json", "[]", {"kind": "launch-missiles"}, {"kind": "updated"}, {"kind": 7}])
def test_a_broken_note_is_ignored_without_harm(make, tmp_path, body):
    runner, bot, _ = make()
    path = _notice(tmp_path, body)
    tick(runner)
    tick(runner, NOW + timedelta(hours=1))
    assert bot.sent == [] and path.exists()


def test_a_version_name_cannot_inject_markup(make, tmp_path):
    runner, bot, _ = make()
    _notice(tmp_path, {"kind": "updated", "version": "<a href=x>v1</a>\n/start"})
    tick(runner)
    assert bot.sent == []                                   # only v1.2.3-like names are accepted


def test_the_backup_file_comes_with_a_warning_that_telegram_keeps_it():
    from secondwind.core.i18n import t
    assert "Telegram" in t("en", "backup.caption", date="2026-12-01")
    assert "Telegram" in t("ru", "backup.caption", date="2026-12-01")
