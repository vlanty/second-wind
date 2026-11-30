"""Keys are checked as they are entered; the chat id is found for the person.
Written before the code."""

import json

import pytest

from installer import core, telegram
from installer.models import claude
from installer.sources import garmin
from installer_fakes import FakeHttp, FakeUI
from secondwind.adapters.llm.claude import TIER_MODELS
from secondwind.apps.collector.sources import garmin as collector_garmin

KEY = "sk-ant-VERY-SECRET"
TOKEN = "123456:VERY-SECRET-TOKEN-abcdefghijkl"
DOWN = core.NetworkError("no route")


def _error(message, kind="invalid_request_error"):
    return {"type": "error", "error": {"type": kind, "message": message}}


# ---- Claude: one token from the cheapest model ----

def test_claude_check_asks_for_one_token_of_the_cheapest_model():
    http = FakeHttp((200, {"content": []}))
    assert claude.check_key(KEY, http).status == "ok"
    call = http.calls[0]
    body = json.loads(call["body"])
    assert call["method"] == "POST" and call["url"] == "https://api.anthropic.com/v1/messages"
    assert body["max_tokens"] == 1 and body["model"] == TIER_MODELS["small"]
    assert call["headers"]["x-api-key"] == KEY and "anthropic-version" in call["headers"]
    assert len(http.calls) == 1


@pytest.mark.parametrize("reply, status", [
    ((401, _error("invalid x-api-key", "authentication_error")), "invalid"),
    ((403, _error("forbidden", "permission_error")), "invalid"),
    ((400, _error("Your credit balance is too low to access the Anthropic API.")), "no_credit"),
    ((402, _error("billing problem", "billing_error")), "no_credit"),
    ((400, _error("something else")), "unavailable"),
    ((429, _error("slow down", "rate_limit_error")), "unavailable"),
    ((529, _error("overloaded", "overloaded_error")), "unavailable"),
    ((500, b"<html>"), "unavailable"),
    (DOWN, "unavailable"),
])
def test_claude_check_tells_the_problems_apart(reply, status):
    result = claude.check_key(KEY, FakeHttp(reply))
    assert result.status == status
    assert KEY not in result.message


# ---- Garmin ----

def test_garmin_check_asks_for_a_token_the_way_the_collector_does():
    http = FakeHttp((200, b"bearer-token"))
    assert garmin.check_key(KEY, http).status == "ok"
    call = http.calls[0]
    assert call["url"] == collector_garmin.BASE_URL + collector_garmin.TOKEN_PATH
    assert call["method"] == "POST" and call["headers"]["Authorization"] == "ApiKey " + KEY


@pytest.mark.parametrize("reply, status", [((401, b""), "invalid"), ((403, b""), "invalid"),
                                           ((503, b""), "unavailable"), (DOWN, "unavailable")])
def test_garmin_check_failures(reply, status):
    assert garmin.check_key(KEY, FakeHttp(reply)).status == status


# ---- Telegram ----

def test_telegram_token_check_returns_the_bot_name():
    result = telegram.check_token(TOKEN, FakeHttp((200, {"ok": True, "result": {"username": "vita_bot"}})))
    assert result.status == "ok" and "vita_bot" in result.message


@pytest.mark.parametrize("reply, status", [
    ((401, {"ok": False}), "invalid"), ((404, {"ok": False}), "invalid"),
    ((502, b"bad"), "unavailable"), (core.NetworkError(f"https://api.telegram.org/bot{TOKEN}/getMe"), "unavailable")])
def test_telegram_token_failures_never_show_the_token(reply, status):
    result = telegram.check_token(TOKEN, FakeHttp(reply))
    assert result.status == status and "VERY-SECRET" not in result.message


def _update(chat_id, text, name="Anna", kind="private"):
    return {"update_id": chat_id, "message": {"text": text, "chat": {"id": chat_id, "type": kind, "first_name": name}}}


def _ok(result):
    return 200, {"ok": True, "result": result}


ME = _ok({"username": "vita_bot"})
NO_HOOK = _ok({"url": ""})


def _find(ui, *replies):
    http = FakeHttp(*replies)
    chat = telegram.find_chat(TOKEN, ui, http, code="abc123", sleep=lambda _s: None)
    return chat, http


def test_chat_id_is_taken_from_the_message_with_the_one_time_code():
    ui = FakeUI(confirms=[True])
    chat, _ = _find(ui, ME, NO_HOOK, _ok([]),
                    _ok([_update(999, "hi", "Stranger"), _update(-5, "/start abc123", kind="group"),
                         _update(42, "/start abc123")]))
    assert chat == "42"
    assert "https://t.me/vita_bot?start=abc123" in ui.text and "Anna" in ui.text
    assert "Stranger" not in ui.text and "VERY-SECRET" not in ui.text


def test_a_chat_is_used_only_after_confirmation():
    ui = FakeUI(confirms=[False, True])
    chat, _ = _find(ui, ME, NO_HOOK, _ok([_update(1, "/start abc123", "Bob")]),
                    _ok([_update(1, "/start abc123", "Bob"), _update(42, "/start abc123")]))
    assert chat == "42"


def test_without_a_message_the_id_can_be_typed_in():
    ui = FakeUI(confirms=[False], answers=["abc", "42"])      # "keep waiting?" no, then a wrong and a right id
    chat, _ = _find(ui, ME, NO_HOOK, *[_ok([])] * telegram.POLLS)
    assert chat == "42"


def test_an_old_webhook_is_removed_only_with_permission():
    ui = FakeUI(confirms=[True, True])
    chat, http = _find(ui, ME, _ok({"url": "https://old.example/webhook"}), _ok(True),
                       _ok([_update(42, "/start abc123")]))
    assert chat == "42" and any(c["url"].endswith("/deleteWebhook") for c in http.calls)


def test_a_refused_webhook_removal_falls_back_to_typing():
    ui = FakeUI(confirms=[False], answers=["42"])
    chat, http = _find(ui, ME, _ok({"url": "https://old.example/webhook"}))
    assert chat == "42" and not any("deleteWebhook" in c["url"] for c in http.calls)


def test_set_webhook_sends_the_secret_in_the_body():
    http = FakeHttp(_ok(True))
    telegram.set_webhook(TOKEN, "https://bot.example", "HOOK-SECRET", http)
    call = http.calls[0]
    assert call["method"] == "POST" and "HOOK-SECRET" not in call["url"]
    assert b"HOOK-SECRET" in call["body"] and b"bot.example%2Fwebhook" in call["body"]


def test_a_refused_webhook_is_an_error_without_the_token():
    with pytest.raises(core.Abort) as e:
        telegram.set_webhook(TOKEN, "https://bot.example", "s", FakeHttp((400, {"ok": False, "description": "bad url"})))
    assert "bad url" in str(e.value) and "VERY-SECRET" not in str(e.value)


def test_webhook_url_is_read_from_telegram():
    assert telegram.webhook_url(TOKEN, FakeHttp(_ok({"url": "https://b/webhook"}))) == "https://b/webhook"


# ---- the bot's photo ----

JPEG = b"\xff\xd8\xff-picture-bytes"


@pytest.mark.parametrize("count, expected", [(0, False), (2, True)])
def test_an_existing_photo_is_noticed(count, expected):
    http = FakeHttp(_ok({"id": 77, "username": "vita_bot"}), _ok({"total_count": count, "photos": []}))
    assert telegram.has_photo(TOKEN, http) is expected
    assert b"user_id=77" in http.calls[1]["body"]


def test_the_photo_is_uploaded_as_a_file():
    http = FakeHttp(_ok(True))
    telegram.set_photo(TOKEN, JPEG, http)
    call = http.calls[0]
    assert call["url"].endswith("/setMyProfilePhoto") and call["method"] == "POST"
    assert call["headers"]["Content-Type"].startswith("multipart/form-data; boundary=")
    assert JPEG in call["body"] and b'attach://' in call["body"] and b'"static"' in call["body"]


def test_a_refused_photo_is_an_error_without_the_token():
    with pytest.raises(core.Abort) as e:
        telegram.set_photo(TOKEN, JPEG, FakeHttp((400, {"ok": False, "description": "bad photo"})))
    assert "bad photo" in str(e.value) and "VERY-SECRET" not in str(e.value)
