"""OpenAI: the API key and its check.

The check is a real request of a few tokens to the cheapest model: only that shows both that the
key works and that the account has credit. It costs a fraction of a cent."""

from __future__ import annotations

import json

from .. import core

TITLE = "OpenAI (OpenAI API)"
SECRET = "openai_api_key"
GUIDE = "openai-key"
HELP = ("platform.openai.com → API keys (the account needs credit). "
        "The key is checked with a tiny request, a fraction of a cent.")
URL = "https://api.openai.com/v1/responses"
CHECK_MODEL = "gpt-6-luna"
# The account cannot pay: no prepaid credit, or a spending limit set by its owner is reached.
CANNOT_PAY = ("insufficient_quota", "credit_balance_exhausted", "organization_spend_limit_exceeded",
              "project_spend_limit_exceeded", "organization_usage_limit_exceeded")


def check_key(key: str, http) -> core.Check:
    body = json.dumps({"model": CHECK_MODEL, "input": "hi", "max_output_tokens": 16, "store": False,
                       "reasoning": {"effort": "none"}}).encode()
    headers = {"Authorization": f"Bearer {key}", "content-type": "application/json"}
    try:
        status, raw = http("POST", URL, headers, body)
    except core.NetworkError:
        return core.Check("unavailable", "Cannot reach the OpenAI API.")
    if status == 200:
        return core.Check("ok", "the key works and the account has credit")
    try:
        error = json.loads(raw).get("error") or {}
        codes = {error.get("code"), error.get("type")}
    except (ValueError, AttributeError, TypeError):
        codes = set()
    if status == 401:
        return core.Check("invalid", "OpenAI rejected this key.")
    if status == 429 and codes & set(CANNOT_PAY):
        return core.Check("no_credit", "The key works, but the account has no credit or reached its spending "
                                       "limit: see platform.openai.com → Billing, then check again.")
    if status == 403:
        return core.Check("unavailable", "OpenAI refused the request (HTTP 403): the key may lack permission, or "
                                         "the service is not offered in this region. The key was not judged.")
    return core.Check("unavailable", f"The OpenAI API answered HTTP {status}; the key was not judged.")
