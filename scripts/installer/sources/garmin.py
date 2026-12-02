"""Garmin Connect: the personal API key and its check (a token request, as the collector does)."""

from __future__ import annotations

from .. import core

TITLE = "Garmin Connect"
SECRET = "garmin_personal_api_key"
GUIDE = "garmin-key"
HELP = ("connect.garmin.com/app/settings/personalApiToken → Create Key. "
        "The key is shown once; valid for 30/90/180 days or 1 year.")
TOKEN_URL = ("https://personal.connectapi.garmin.com"
             "/personalapitoken-service/personal-api/personal-api-key/token")


def check_key(key: str, http) -> core.Check:
    try:
        status, _ = http("POST", TOKEN_URL, {"Accept": "*/*", "Authorization": "ApiKey " + key}, None)
    except core.NetworkError:
        return core.Check("unavailable", "Cannot reach Garmin.")
    if status == 200:
        return core.Check("ok", "Garmin accepted the key")
    if status in (401, 403):
        return core.Check("invalid", "Garmin rejected this key: it may have expired or been deleted.")
    return core.Check("unavailable", f"Garmin answered HTTP {status}; the key was not judged.")
