"""When the bot writes to its owner by itself (a VPS install, where nobody watches a console).

Pure rules: which problems exist now, and which of them have not been reported in the last day.
`secondwind.apps.bot.alerts` sends the messages and keeps the `sent` memory.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from secondwind.core.freshness import STALE_AFTER
from secondwind.core.i18n import t

FAIL_AFTER = timedelta(hours=9)        # no successful run for two collector cycles (4 h) and a bit
REPEAT = timedelta(hours=24)           # the same problem is reported once a day
LOW_DISK = 0.10                        # free share of the data disk
AUTH_PREFIX = "auth:"                  # how the collector marks a rejected key (collector/main.py)


@dataclass(frozen=True)
class Alert:
    kind: str
    text: str


@dataclass
class Result:
    alerts: list[Alert] = field(default_factory=list)
    sent: dict[str, str] = field(default_factory=dict)       # kind -> when it was last reported (ISO, UTC)


def _problems(rows: list[dict], enabled: list[str], now: datetime, disk_free: float | None, db_ok: bool,
              lang: str) -> dict[str, str]:
    """Every problem there is right now: kind -> text."""
    if not db_ok:
        return {"db": t(lang, "alert.db")}
    found: dict[str, str] = {}
    by_source = {r["source"]: r for r in rows}
    for name in enabled:
        row = by_source.get(name)
        last_ok = row.get("last_success_at") if row else None
        status = (row or {}).get("last_status")
        error = (row or {}).get("last_error") or ""
        if status not in (None, "ok") and error.startswith(AUTH_PREFIX):
            found[f"key:{name}"] = t(lang, "alert.key", source=name)
        elif status not in (None, "ok") and (last_ok is None or now - last_ok > FAIL_AFTER):
            found[f"sync:{name}"] = t(lang, "alert.sync", source=name)
        elif last_ok is None or now - last_ok > STALE_AFTER:
            found[f"stale:{name}"] = t(lang, "alert.stale", source=name)
    if disk_free is not None and disk_free < LOW_DISK:
        found["disk"] = t(lang, "alert.disk", free=f"{disk_free * 100:.0f}")
    return found


def check(rows: list[dict], enabled: list[str], *, now: datetime, disk_free: float | None, db_ok: bool,
          sent: dict[str, str], lang: str = "en") -> Result:
    """The alerts to send now, and the new `sent` memory.

    A problem is reported at once, then not again for a day while it lasts; a problem that is gone
    is forgotten, so its return is reported at once."""
    problems = _problems(rows, enabled, now, disk_free, db_ok, lang)
    # With the database down nothing else can be judged: what was reported stays reported.
    result = Result(sent=dict(sent) if not db_ok else {k: v for k, v in sent.items() if k in problems})
    for kind, text in problems.items():
        before = result.sent.get(kind)
        if before is None or now - datetime.fromisoformat(before) >= REPEAT:
            result.alerts.append(Alert(kind, text))
            result.sent[kind] = now.isoformat()
    return result
