"""Vita's stickers: a small reaction after some replies (core: which one, never how it is sent).

Only where there is a clear reason, so they stay meaningful: a high-readiness morning, a sharp jump
in load, a low-recovery morning, data that stopped syncing, an off-topic question. Never with
warning symptoms or a crisis. The files are made by scripts/make_stickers.py from docs/vita/stickers/.
"""

from __future__ import annotations

from pathlib import Path

DIR = Path(__file__).resolve().parent.parent / "assets" / "stickers"
NAMES = ("joy", "recharge", "overload", "unplugged", "check")

JOY_FROM = 75          # readiness "high" and above
RECHARGE_BELOW = 50    # readiness "low" and "poor"
OVERLOAD_ABOVE = 1.5   # the load ratio of training status "overreaching"

_AFTER_REPLY = {"filter.off_topic": "check"}


def path(name: str) -> Path:
    return DIR / f"{name}.webp"


def enabled(user: dict) -> bool:
    """On unless the user turned them off in /settings."""
    return (user.get("settings") or {}).get("stickers", True) is not False


def for_today(readiness_score: float | None, load_ratio: float | None, stale: bool) -> str | None:
    if stale:
        return "unplugged"                     # the numbers below are not fresh: say so first
    if load_ratio is not None and load_ratio > OVERLOAD_ABOVE:
        return "overload"
    if readiness_score is None:
        return None
    if readiness_score < RECHARGE_BELOW:
        return "recharge"
    if readiness_score >= JOY_FROM:
        return "joy"
    return None


def for_status(stale: bool) -> str | None:
    return "unplugged" if stale else None


def after_reply(route_key: str) -> str | None:
    return _AFTER_REPLY.get(route_key)
