"""BOT_MODE=polling: the bot fetches its messages from Telegram itself (no domain, no HTTPS, no
open port). Webhook stays the default, so cloud installs are unchanged. Written before the code."""

import os

os.environ.setdefault("TELEGRAM_BOT_TOKEN", "123456:test-token-not-real")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from secondwind.apps.bot import main  # noqa: E402
from secondwind.apps.bot.config import BotConfig, ConfigError  # noqa: E402

BOT = {"TELEGRAM_BOT_TOKEN": "1:x", "TELEGRAM_CHAT_ID": "42", "OWNER_USER_ID": "u-1",
       "PLATFORM": "vps", "DATABASE_URL": "postgresql://sw:pw@db:5432/sw"}


def test_mode_is_webhook_unless_told_otherwise():
    assert BotConfig.from_env({**BOT, "PLATFORM": "gcp", "GCP_PROJECT": "p", "BQ_DATASET": "d"}).bot_mode == "webhook"
    assert BotConfig.from_env({**BOT, "BOT_MODE": ""}).bot_mode == "webhook"
    assert BotConfig.from_env({**BOT, "BOT_MODE": "polling"}).bot_mode == "polling"
    with pytest.raises(ConfigError) as e:
        BotConfig.from_env({**BOT, "BOT_MODE": "carrier-pigeon"})
    assert "BOT_MODE" in str(e.value)


class Calls:
    def __init__(self, monkeypatch):
        self.log = []
        # Telegram's own bot object refuses new attributes on an instance: its class is patched.
        for target, name, label in ((main.tg, "initialize", "Application"), (main.tg, "start", "Application"),
                                    (main.tg, "stop", "Application"), (main.tg, "shutdown", "Application"),
                                    (main.tg.updater, "start_polling", "Updater"), (main.tg.updater, "stop", "Updater"),
                                    (type(main.tg.bot), "delete_webhook", "ExtBot")):
            monkeypatch.setattr(target, name, self._make(f"{label}.{name}"))

        async def no_menu(bot):
            pass

        monkeypatch.setattr(main, "setup_menu", no_menu)

    def _make(self, label):
        async def call(*a, **kw):
            self.log.append((label, kw))
        return call

    @property
    def names(self):
        return [name for name, _ in self.log]


def _env(monkeypatch, **extra):
    for k, v in {**BOT, "DATA_SOURCES": "garmin", **extra}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(main, "for_env", lambda env: type("P", (), {"prepare": lambda self: None})())


def test_polling_mode_removes_the_old_webhook_and_starts_polling(monkeypatch):
    _env(monkeypatch, BOT_MODE="polling")
    calls = Calls(monkeypatch)
    with TestClient(main.app):
        assert calls.names[:4] == ["Application.initialize", "ExtBot.delete_webhook", "Application.start",
                                   "Updater.start_polling"]
        assert dict(calls.log[1][1]).get("drop_pending_updates") is not True     # messages sent while it was down are kept
    assert calls.names[-3:] == ["Updater.stop", "Application.stop", "Application.shutdown"]


def test_webhook_mode_does_not_poll(monkeypatch):
    _env(monkeypatch, BOT_MODE="webhook", GCP_PROJECT="p", BQ_DATASET="d", PLATFORM="gcp")
    calls = Calls(monkeypatch)
    with TestClient(main.app):
        pass
    assert calls.names == ["Application.initialize"]


def test_polling_mode_does_not_need_a_webhook_secret(monkeypatch):
    _env(monkeypatch, BOT_MODE="polling")
    monkeypatch.delenv("TELEGRAM_WEBHOOK_SECRET", raising=False)
    Calls(monkeypatch)
    with TestClient(main.app) as c:
        assert c.get("/health").status_code == 200


def test_updates_posted_to_the_webhook_are_not_processed_while_polling(monkeypatch):
    _env(monkeypatch, BOT_MODE="polling")
    seen = []

    async def process(update):
        seen.append(update.update_id)

    monkeypatch.setattr(main.tg, "process_update", process)
    monkeypatch.setattr(main, "WEBHOOK_SECRET", "s3cret-value")
    Calls(monkeypatch)
    with TestClient(main.app) as c:
        r = c.post("/webhook", json={"update_id": 5}, headers={"X-Telegram-Bot-Api-Secret-Token": "s3cret-value"})
    assert r.status_code == 404 and seen == []


def test_a_conflict_with_another_poller_is_reported_without_the_token(monkeypatch, caplog):
    """Two bots polling one token make Telegram answer 409; the log says so in words."""
    from telegram.error import Conflict
    _env(monkeypatch, BOT_MODE="polling")
    calls = Calls(monkeypatch)

    async def conflict(*a, **kw):
        raise Conflict("terminated by other getUpdates request; token 123456:test-token-not-real")

    monkeypatch.setattr(main.tg.updater, "start_polling", conflict)
    with pytest.raises(Exception), TestClient(main.app):
        pass
    assert "123456:test-token-not-real" not in caplog.text
    assert any("another" in r.getMessage().lower() for r in caplog.records)
    assert calls.names[0] == "Application.initialize"
