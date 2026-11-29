"""Personal norms (docs/methods.md): the athlete's own normal range of a daily value, from the
last WINDOW_DAYS days measured by the same source and method as the latest value. After a change
of watch (another source or method) the norm is rebuilt from the new days only.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import date, timedelta

from secondwind.core.i18n import t

WINDOW_DAYS = 28      # ending yesterday; today is what is compared
MIN_DAYS = 14         # days with the same source and method needed for a norm
K = 2.5               # half-width = K x median absolute deviation (checked on real data: 10-20% of days outside)
# metric -> (value column, source column, method column, minimum half-width)
METRICS = {
    "resting_hr": ("resting_hr", "rhr_source", "rhr_method", 2),
    "hrv": ("hrv_last_night", "hrv_source", "hrv_method", 3),
    "sleep": ("sleep_seconds", "sleep_source", "sleep_method", 1800),
}


@dataclass
class Norm:
    median: float | None
    low: float | None
    high: float | None
    days: int
    source: str | None
    method: str | None
    recalibrating: bool = False

    def status(self, value: float | None) -> str | None:
        if value is None or self.median is None or self.low is None or self.high is None:
            return None
        return "below" if value < self.low else "above" if value > self.high else "within"


def norm(rows: list[dict], metric: str, today: date) -> Norm:
    col, src, meth, floor = METRICS[metric]
    with_value = sorted((r for r in rows if r.get(col) is not None), key=lambda r: r["date"])
    if not with_value:
        return Norm(None, None, None, 0, None, None)
    source, method = with_value[-1].get(src), with_value[-1].get(meth)
    start = today - timedelta(days=WINDOW_DAYS)
    window = [r for r in with_value if start <= r["date"] < today]
    same = [float(r[col]) for r in window if r.get(src) == source and r.get(meth) == method]
    if len(same) < MIN_DAYS:
        changed = any(r.get(src) != source or r.get(meth) != method for r in window)
        return Norm(None, None, None, len(same), source, method, recalibrating=changed)
    med = statistics.median(same)
    half = max(K * statistics.median(abs(v - med) for v in same), floor)
    return Norm(med, med - half, med + half, len(same), source, method)


def _fmt(metric: str, v: float) -> str:
    if metric == "sleep":
        return f"{int(v) // 3600}:{int(v) % 3600 // 60:02d}"
    return f"{v:.0f}"


def note(n: Norm, metric: str, value: float | None, on: date | None = None) -> str:
    """One line for the model's data; `on` is the date of `value` (today's values may still change)."""
    name = {"resting_hr": "Resting HR", "hrv": "Night HRV", "sleep": "Sleep"}[metric]
    if n.recalibrating:
        return f"{name}: norm being rebuilt after a change of source or method ({n.days} of {MIN_DAYS} days)"
    if n.median is None or n.low is None or n.high is None:
        return f"{name}: no norm yet ({n.days} of {MIN_DAYS} days)"
    when = f" ({on.isoformat()})" if on else ""
    latest = f"; latest{when} {_fmt(metric, value)} -> {n.status(value)}" if value is not None else ""
    return (f"{name}: norm {_fmt(metric, n.median)} ({_fmt(metric, n.low)}–{_fmt(metric, n.high)}), "
            f"{n.days} days, {n.source}/{n.method}{latest}")


def short_text(n: Norm, lang: str, metric: str = "resting_hr") -> str:
    """For the bot's answers: "norm 44–48" or "norm being rebuilt: 3 of 14 days"."""
    if n.recalibrating:
        return t(lang, "norm.recalibrating", n=n.days, need=MIN_DAYS)
    if n.median is None or n.low is None or n.high is None:
        return ""
    show = (lambda v: t(lang, "fmt.hm", h=int(v) // 3600, m=int(v) % 3600 // 60)) if metric == "sleep" else (lambda v: _fmt(metric, v))
    return t(lang, "norm.range", lo=show(n.low), hi=show(n.high))
