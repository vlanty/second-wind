"""Claude: the API key and its check.

The check is a real request for one token from the cheapest model: only that shows both that the
key works and that the account has credit. It costs a fraction of a cent."""

from __future__ import annotations

import json

from .. import core

TITLE = "Claude (Anthropic API)"
SECRET = "anthropic_api_key"
GUIDE = "claude-key"
HELP = ("console.anthropic.com → API Keys (the account needs credit). "
        "The key is checked with a one-token request, a fraction of a cent.")
URL = "https://api.anthropic.com/v1/messages"
CHECK_MODEL = "claude-haiku-5-5"


def check_key(key: str, http) -> core.Check:
    body = json.dumps({"model": CHECK_MODEL, "max_tokens": 1,
                       "messages": [{"role": "user", "content": "hi"}]}).encode()
    headers = {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    try:
        status, raw = http("POST", URL, headers, body)
    except core.NetworkError:
        return core.Check("unavailable", "Cannot reach the Anthropic API.")
    if status == 200:
        return core.Check("ok", "the key works and the account has credit")
    try:
        error = json.loads(raw).get("error") or {}
    except (ValueError, AttributeError):
        error = {}
    if status in (401, 403):
        return core.Check("invalid", "Anthropic rejected this key.")
    if status == 402 or error.get("type") == "billing_error" or "credit balance" in str(error.get("message", "")):
        return core.Check("no_credit", "The key works, but the account has no credit: add some in "
                                       "console.anthropic.com → Billing, then check again.")
    return core.Check("unavailable", f"The Anthropic API answered HTTP {status}; the key was not judged.")
