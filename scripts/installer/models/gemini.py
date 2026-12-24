"""Gemini (Google): the key of a server install and its check, and where Vertex AI runs it in Google Cloud.

In Google Cloud no key is typed: the bot reaches Gemini through Vertex AI under its own service account
(see clouds/gcp.py). On a server a Gemini API key is needed, and only one of a project with billing:
Google may use what is sent with an unpaid key to improve its products, and here that is health data.
Google cannot be asked whether a key is paid, so the check calls a model that has no free tier: only a
paid key gets an answer. It costs a fraction of a cent."""

from __future__ import annotations

import json

from .. import core

TITLE = "Gemini (Google)"
SECRET = "gemini_api_key"
GUIDE = "gemini-key"
HELP = ("aistudio.google.com → Get API key, in a Google Cloud project with billing turned on. A key without "
        "billing is refused: Google may use what it is sent to improve its products. The key is checked with a "
        "tiny request, a fraction of a cent.")
URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
CHECK_MODEL = "gemini-4-carbon"         # no free tier: it answers only a key with billing
VERTEX_MODEL = "gemini-3.5-flash-lite"  # the cheapest, for the check in Google Cloud

UNPAID = ("Google accepted the key, but its project has no billing: Google may use what is sent with an unpaid "
          "key to improve its products. Turn billing on for the key's project (console.cloud.google.com → "
          "Billing, or aistudio.google.com → the key → Set up billing), then check again.")


def tiny_request() -> bytes:
    return json.dumps({"contents": [{"role": "user", "parts": [{"text": "hi"}]}],
                       "generationConfig": {"maxOutputTokens": 16, "thinkingConfig": {"thinkingLevel": "LOW"}}}).encode()


def error_of(raw: bytes) -> tuple[str, str, set[str]]:
    """(status, message, reasons) of a Google error body; empty when it is not one."""
    try:
        error = json.loads(raw).get("error") or {}
        reasons = {d.get("reason") for d in error.get("details") or [] if isinstance(d, dict)}
        return str(error.get("status") or ""), str(error.get("message") or ""), {r for r in reasons if r}
    except (ValueError, AttributeError, TypeError):
        return "", "", set()


def check_key(key: str, http) -> core.Check:
    headers = {"x-goog-api-key": key, "content-type": "application/json"}
    try:
        status, raw = http("POST", URL.format(model=CHECK_MODEL), headers, tiny_request())
    except core.NetworkError:
        return core.Check("unavailable", "Cannot reach the Gemini API.")
    if status == 200:
        return core.Check("ok", "the key works and its project has billing")
    kind, message, reasons = error_of(raw)
    lowered = message.lower()
    if "API_KEY_INVALID" in reasons or "api key not valid" in lowered or status == 401:
        return core.Check("invalid", "Google rejected this key.")
    if status == 429 and ("free_tier" in lowered or "free tier" in lowered or "limit: 0" in lowered):
        return core.Check("no_credit", UNPAID)
    if status == 402 or kind == "FAILED_PRECONDITION" or "billing" in lowered:
        return core.Check("no_credit", "The key works, but its project cannot pay: buy credits at "
                                       "aistudio.google.com/billing, or turn billing on for the project "
                                       "(console.cloud.google.com → Billing), then check again.")
    if status == 403 and "SERVICE_DISABLED" not in reasons:
        return core.Check("invalid", "Google refused this key (it may be restricted, blocked or reported as "
                                     "leaked): make a new one.")
    return core.Check("unavailable", f"The Gemini API answered HTTP {status}; the key was not judged.")


def vertex_location(region: str) -> str:
    """Where Vertex AI runs Gemini for an install in this region (the same rule as terraform/main.tf):
    the EU or US multi-region keeps the data there; elsewhere the global endpoint, with no such promise."""
    if region.startswith("europe-"):
        return "eu"
    if region.startswith("us-"):
        return "us"
    return "global"


def vertex_url(project: str, location: str, model: str = VERTEX_MODEL) -> str:
    host = "aiplatform.googleapis.com" if location == "global" else f"aiplatform.{location}.rep.googleapis.com"
    return (f"https://{host}/v1/projects/{project}/locations/{location}/publishers/google/models/"
            f"{model}:generateContent")
