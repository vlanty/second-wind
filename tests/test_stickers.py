"""Vita's stickers in the bot. Written before the code.

A sticker is a small reaction after a reply, not every time: a good morning, a heavy week, a
low-recovery morning, data that stopped syncing, an off-topic question. Never with warning
symptoms or a crisis: a cartoon there would be out of place. The user can turn them off in
/settings."""

import asyncio
from datetime import datetime, timedelta, timezone

import pytest
from PIL import Image

from secondwind.apps.bot import handlers, user_ui
from secondwind.core import stickers
from secondwind.core.i18n import t


# ---------- which sticker ----------

@pytest.mark.parametrize("score,ratio,stale,want", [
    (88, 1.1, False, "joy"),            # high readiness
    (96, 1.0, False, "joy"),
    (60, 1.1, False, None),             # an ordinary day: no sticker
    (40, 1.0, False, "recharge"),       # low readiness
    (88, 1.6, False, "overload"),       # a sharp jump in load beats a good morning
    (40, 1.6, False, "overload"),
    (88, 1.1, True, "unplugged"),       # stale data: the estimates themselves are in doubt
    (None, None, False, None),          # nothing to judge
])
def test_today(score, ratio, stale, want):
    assert stickers.for_today(score, ratio, stale) == want


@pytest.mark.parametrize("key,want", [
    ("filter.off_topic", "check"),
    ("filter.red_flag", None), ("filter.emergency", None), ("filter.crisis", None),   # never
    ("filter.injection", None), ("filter.thanks", None), ("kb.explain", None),
])
def test_after_a_reply(key, want):
    assert stickers.after_reply(key) == want


def test_status_with_a_stale_source():
    assert stickers.for_status(stale=True) == "unplugged"
    assert stickers.for_status(stale=False) is None


def test_every_sticker_is_a_valid_telegram_sticker():
    for name in stickers.NAMES:
        path = stickers.path(name)
        assert path.exists(), name
        assert path.stat().st_size < 512 * 1024, name
        with Image.open(path) as img:
            assert img.format == "WEBP" and img.size == (512, 512) and img.mode == "RGBA", name
            assert img.getpixel((2, 2))[3] == 0, name                    # round, transparent corners


# ---------- the setting ----------

class FakeStore:
    def __init__(self):
        self.settings = {}

    def update_settings(self, uid, values):
        self.settings.update(values)


def test_stickers_are_on_by_default_and_can_be_turned_off():
    assert stickers.enabled({}) and stickers.enabled({"settings": {}})
    assert not stickers.enabled({"settings": {"stickers": False}})
    store = FakeStore()
    assert user_ui.apply_setting(store, "u", "stickers", "off") and store.settings == {"stickers": False}
    text, kb = user_ui.render_settings("ru", {"stickers": False}, {})
    assert t("ru", "set.stickers", v=t("ru", "set.off")) in text
    datas = [b.callback_data for row in kb.inline_keyboard for b in row]
    assert "set:stickers:on" in datas


# ---------- sending ----------

class FakeMessage:
    def __init__(self):
        self.sent = []

    async def reply_sticker(self, sticker):
        self.sent.append(sticker)
        return type("M", (), {"sticker": type("S", (), {"file_id": "FILE1"})()})()


def _update(msg):
    return type("U", (), {"effective_message": msg, "message": msg, "callback_query": None})()


def test_a_sticker_is_sent_once_as_a_file_then_by_its_telegram_id(monkeypatch):
    monkeypatch.setattr(handlers, "_STICKER_IDS", {})
    msg = FakeMessage()
    asyncio.run(handlers._sticker(_update(msg), {}, "joy"))
    asyncio.run(handlers._sticker(_update(msg), {}, "joy"))
    assert hasattr(msg.sent[0], "read") or isinstance(msg.sent[0], (bytes, bytearray))   # the file
    assert msg.sent[1] == "FILE1"                                                         # then the id


def test_no_sticker_when_turned_off_or_none(monkeypatch):
    monkeypatch.setattr(handlers, "_STICKER_IDS", {})
    msg = FakeMessage()
    asyncio.run(handlers._sticker(_update(msg), {"settings": {"stickers": False}}, "joy"))
    asyncio.run(handlers._sticker(_update(msg), {}, None))
    assert msg.sent == []


def test_a_failed_sticker_never_breaks_the_reply(monkeypatch):
    class Broken(FakeMessage):
        async def reply_sticker(self, sticker):
            raise RuntimeError("telegram is down")
    monkeypatch.setattr(handlers, "_STICKER_IDS", {})
    asyncio.run(handlers._sticker(_update(Broken()), {}, "joy"))          # no exception
