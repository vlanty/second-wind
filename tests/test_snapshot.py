"""Data snapshot (architecture 2.6): the context for the model is built once per data version and
day, then read from the store. Written before the code."""

import asyncio
import json
from datetime import date, timedelta

import pytest

from secondwind.adapters.state.memory import MemoryStore
from secondwind.apps.bot import handlers
from secondwind.core.ports import LLMResponse


class LLM:
    def __init__(self):
        self.requests = []

    def complete(self, req):
        self.requests.append(req)
        if req.task == "classify":
            return LLMResponse(json.dumps({"label": "health"}), "h", 400, 10, 0.0002)
        if req.task == "rewrite":
            return LLMResponse(json.dumps({"follow_up": False, "question": "x"}), "h", 300, 10, 0.0001)
        return LLMResponse("SCOPE: yes\nок", "s", 5000, 300, 0.01)

    def answered(self):
        return [r for r in self.requests if r.task not in ("classify", "rewrite")]


class Msg:
    def __init__(self, text):
        self.text, self.sent = text, []

    async def reply_text(self, text, **kw):
        self.sent.append(text)


class Upd:
    effective_user = None
    callback_query = None

    def __init__(self, text):
        self.message = self.effective_message = Msg(text)
        self.effective_chat = type("C", (), {"id": 42})()


@pytest.fixture
def bot(monkeypatch):
    store = MemoryStore()
    calls = {"context": 0, "inputs": 0}
    version = {"v": "sync-1"}
    for k, v in {"TELEGRAM_CHAT_ID": "42", "OWNER_USER_ID": "u-1", "BOT_LANGUAGE": "ru"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(handlers, "_store", lambda: store)
    monkeypatch.setattr(handlers, "_bq", lambda update: None)

    def context(bq):
        calls["context"] += 1
        return f"DATA v{calls['context']}"

    def inputs(update):
        calls["inputs"] += 1
        return {"lthr": 169}

    monkeypatch.setattr(handlers, "_context", context)
    monkeypatch.setattr(handlers, "_athlete_inputs", inputs)
    monkeypatch.setattr(handlers, "_data_version", lambda update: version["v"])
    llm = LLM()
    monkeypatch.setattr(handlers, "_llm", lambda: llm)

    def ask(text, command=None):
        store.update_guard("u-1", {})
        u = Upd(text)
        asyncio.run(command(u, None) if command else handlers.on_text(u, None))
        return u.message.sent
    ask.store, ask.calls, ask.version, ask.llm = store, calls, version, llm
    return ask


def data_in(req):
    return req.messages[0]["content"][:req.cache_prefix] if req.cache_prefix else req.messages[0]["content"]


def test_the_context_is_built_once_per_data_version(bot):
    bot("почему у меня вырос пульс покоя?")
    bot("что мне сделать, чтобы лучше спать?")
    assert bot.calls == {"context": 1, "inputs": 1}
    first, second = bot.llm.answered()
    assert data_in(first) == data_in(second) and "DATA v1" in data_in(second)      # same bytes: prompt cache hits


def test_a_new_sync_or_a_new_day_rebuilds_it(bot):
    bot("почему у меня вырос пульс покоя?")
    bot.version["v"] = "sync-2"
    bot("что мне сделать, чтобы лучше спать?")
    assert bot.calls["context"] == 2
    snap = bot.store.get_snapshot("u-1")
    bot.store.put_snapshot("u-1", {**snap, "day": (date.today() - timedelta(days=1)).isoformat()})
    bot("а как с нагрузкой дела, стоит ли отдыхать?")
    assert bot.calls["context"] == 3


def test_without_a_data_version_nothing_is_stored(bot):
    bot.version["v"] = ""
    bot("почему у меня вырос пульс покоя?")
    bot("что мне сделать, чтобы лучше спать?")
    assert bot.calls["context"] == 2 and bot.store.get_snapshot("u-1") is None


def test_a_broken_store_still_answers(bot, monkeypatch):
    def broken(uid):
        raise RuntimeError("firestore down")
    monkeypatch.setattr(bot.store, "get_snapshot", broken)
    assert "ок" in bot("почему у меня вырос пульс покоя?")[-1]


def test_commands_use_the_snapshot_too(bot):
    bot("почему у меня вырос пульс покоя?")
    bot("", command=handlers.cmd_coach)
    assert bot.calls == {"context": 1, "inputs": 1} and "DATA v1" in bot.llm.answered()[-1].messages[0]["content"]


def test_zones_in_the_athlete_note_come_from_the_snapshot(bot, monkeypatch):
    seen = []
    monkeypatch.setattr(handlers, "compute_zones", lambda profile, inputs, rhr: seen.append(inputs) or None)
    bot("почему у меня вырос пульс покоя?")
    bot("что мне сделать, чтобы лучше спать?")
    assert seen == [{"lthr": 169}, {"lthr": 169}] and bot.calls["inputs"] == 1
