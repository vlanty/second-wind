"""Telegram: check the bot token, find the owner's chat, set the webhook.

The token is part of every request address, so addresses never appear in messages."""

from __future__ import annotations

import json
import re
import time
import urllib.parse
import uuid

from . import core

API = "https://api.telegram.org/bot{token}/{method}"
HELP = "In Telegram open @BotFather, send /newbot and copy the token it gives."
GUIDE = "telegram-bot"
CHAT_HELP = "The bot answers only one chat: yours."
POLLS = 6                  # long polls of POLL_SECONDS before asking whether to keep waiting
POLL_SECONDS = 10


def _call(token: str, method: str, http, params: dict | None = None) -> tuple[int, dict]:
    url = API.format(token=token, method=method)
    try:
        if params is None:
            status, body = http("GET", url, {}, None)
        else:
            status, body = http("POST", url, {"Content-Type": "application/x-www-form-urlencoded"},
                                urllib.parse.urlencode(params).encode())
    except core.NetworkError:
        raise core.NetworkError(f"cannot reach Telegram ({method})") from None
    try:
        data = json.loads(body)
    except ValueError:
        data = {}
    return status, data if isinstance(data, dict) else {}


def check_token(token: str, http) -> core.Check:
    if not re.fullmatch(r"\d+:[A-Za-z0-9_-]+", token):
        return core.Check("invalid", "A token looks like 123456789:AAH…; copy it whole, digits included.")
    try:
        status, data = _call(token, "getMe", http)
    except core.NetworkError as e:
        return core.Check("unavailable", str(e))
    if status == 200 and data.get("ok"):
        return core.Check("ok", f"the bot is @{data['result'].get('username', '?')}")
    if status in (401, 404):
        return core.Check("invalid", "Telegram does not know this token.")
    return core.Check("unavailable", f"Telegram answered HTTP {status}.")


def webhook_url(token: str, http) -> str:
    status, data = _call(token, "getWebhookInfo", http)
    if status != 200 or not data.get("ok"):
        raise core.Abort(f"Telegram did not report the webhook (HTTP {status})")
    return data["result"].get("url", "")


def set_webhook(token: str, bot_url: str, secret: str, http) -> None:
    status, data = _call(token, "setWebhook", http, {"url": f"{bot_url}/webhook", "secret_token": secret})
    if status != 200 or not data.get("ok"):
        raise core.Abort(f"Telegram refused the webhook: {data.get('description', f'HTTP {status}')}")


def has_photo(token: str, http) -> bool:
    """Whether the bot already has a profile picture."""
    status, me = _call(token, "getMe", http)
    if status != 200 or not me.get("ok"):
        raise core.Abort("Telegram rejected the stored bot token")
    status, data = _call(token, "getUserProfilePhotos", http, {"user_id": me["result"]["id"], "limit": 1})
    if status != 200 or not data.get("ok"):
        raise core.Abort(f"Telegram did not report the bot's picture (HTTP {status})")
    return bool(data["result"].get("total_count"))


def set_photo(token: str, jpeg: bytes, http) -> None:
    """setMyProfilePhoto takes the picture only as an uploaded file (multipart)."""
    boundary = uuid.uuid4().hex
    photo = json.dumps({"type": "static", "photo": "attach://picture"})
    body = b"".join([
        f'--{boundary}\r\nContent-Disposition: form-data; name="photo"\r\n\r\n{photo}\r\n'.encode(),
        f'--{boundary}\r\nContent-Disposition: form-data; name="picture"; filename="avatar.jpg"\r\n'
        "Content-Type: image/jpeg\r\n\r\n".encode(),
        jpeg, f"\r\n--{boundary}--\r\n".encode()])
    try:
        status, raw = http("POST", API.format(token=token, method="setMyProfilePhoto"),
                           {"Content-Type": f"multipart/form-data; boundary={boundary}"}, body)
    except core.NetworkError:
        raise core.NetworkError("cannot reach Telegram (setMyProfilePhoto)") from None
    try:
        data = json.loads(raw)
    except ValueError:
        data = {}
    if status != 200 or not data.get("ok"):
        raise core.Abort(f"Telegram refused the picture: {data.get('description', f'HTTP {status}')}")


def _typed_chat(ui) -> str:
    ui.say("How to find the id by hand: docs/operations.md, Troubleshooting.")
    while True:
        value = ui.ask("Your chat id (a number)")
        if re.fullmatch(r"-?\d+", value):
            return value
        ui.say("The chat id is a number.")


def find_chat(token: str, ui, http, code: str, sleep=time.sleep) -> str:
    """The chat that sends the one-time code to the bot, confirmed by the person."""
    status, me = _call(token, "getMe", http)
    if status != 200 or not me.get("ok"):
        raise core.Abort("Telegram rejected the stored bot token")
    if webhook_url(token, http):
        # While a webhook is set, Telegram does not let the installer read messages.
        if not ui.confirm("This bot already delivers its messages to a server. Disconnect it to find your chat id? "
                          "(The webhook step connects it again.)"):
            return _typed_chat(ui)
        _call(token, "deleteWebhook", http, {})
    ui.say(f"Open https://t.me/{me['result']['username']}?start={code} and press Start.")
    refused: set[int] = set()
    while True:
        for _ in range(POLLS):
            _, data = _call(token, "getUpdates", http, {"timeout": POLL_SECONDS, "offset": -100})
            for update in data.get("result") or []:
                message = update.get("message") or {}
                chat = message.get("chat") or {}
                if (message.get("text") != f"/start {code}" or chat.get("type") != "private"
                        or chat.get("id") in refused):
                    continue
                who = " ".join(filter(None, [chat.get("first_name"), chat.get("last_name")])) or "someone"
                if chat.get("username"):
                    who += f" (@{chat['username']})"
                if ui.confirm(f"Message from {who}, chat id {chat['id']}. Is that you?"):
                    return str(chat["id"])
                refused.add(chat["id"])
            sleep(1)
        if not ui.confirm("No message yet. Keep waiting?", default=True):
            return _typed_chat(ui)
