"""Personal norms (item 6, docs/methods.md): 28 days, same source and method. Written before the code."""

from datetime import date, timedelta
from pathlib import Path

import pytest

from secondwind.apps.bot import handlers
from secondwind.core import baselines
from secondwind.core.i18n import t
from secondwind.core.router import route

TODAY = date(2026, 11, 29)


def rows(values, metric="resting_hr", source="garmin", method="lowest_30min_mean_24h", start=None):
    col, src, meth, _ = baselines.METRICS[metric]
    start = start or TODAY - timedelta(days=len(values) - 1)        # the last value is today
    return [{"date": start + timedelta(days=i), col: v, src: source, meth: method} for i, v in enumerate(values)]


def test_median_and_a_robust_range():
    data = rows([46, 47, 45, 46, 48, 46, 47, 45, 46, 44, 47, 46, 45, 46, 50, 46] + [44])     # today last
    n = baselines.norm(data, "resting_hr", TODAY)
    assert n.median == 46 and n.days == 16 and not n.recalibrating
    assert (n.low, n.high) == (46 - 2.5, 46 + 2.5)                          # MAD 1 x 2.5 = 2.5 > floor 2
    assert n.status(43) == "below" and n.status(44) == "within" and n.status(49) == "above"


def test_a_minimum_width_keeps_a_steady_metric_from_alarming():
    n = baselines.norm(rows([46] * 20 + [46]), "resting_hr", TODAY)
    assert (n.low, n.high) == (44, 48)


def test_today_and_older_days_are_not_in_the_window():
    data = rows([90] * 10, start=TODAY - timedelta(days=60)) + rows([46] * 15 + [70])
    n = baselines.norm(data, "resting_hr", TODAY)
    assert n.median == 46 and n.days == 15


def test_after_a_new_watch_the_norm_is_rebuilt():
    old = rows([46] * 20, start=TODAY - timedelta(days=28))
    new = rows([52] * 8 + [53], source="apple_health", method="apple_resting", start=TODAY - timedelta(days=8))
    n = baselines.norm(old + new, "resting_hr", TODAY)
    assert n.recalibrating and n.days == 8 and n.median is None and n.source == "apple_health"


def test_too_little_history_gives_no_norm():
    assert baselines.norm(rows([46] * 5), "resting_hr", TODAY).median is None


def test_the_text_for_the_model_and_the_bot():
    n = baselines.norm(rows([46] * 20 + [44]), "resting_hr", TODAY)
    assert "norm 46 (44–48)" in baselines.note(n, "resting_hr", 44)
    assert t("ru", "norm.range", lo="44", hi="48") in baselines.short_text(n, "ru")
    re = baselines.norm(rows([46] * 20, start=TODAY - timedelta(days=28)) + rows([52] * 3, source="x", method="y",
                         start=TODAY - timedelta(days=3)), "resting_hr", TODAY)
    assert "3" in baselines.short_text(re, "ru") and t("ru", "norm.recalibrating", n=3, need=14) == baselines.short_text(re, "ru")


def test_the_day_answer_shows_the_norm(monkeypatch):
    class Reader:
        def get_health_last_days(self, days):
            return [{"date": date.today(), "resting_hr": 44}]

        def get_norm_inputs(self, start, end):
            return rows([46] * 20 + [44], start=date.today() - timedelta(days=20))
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    monkeypatch.setenv("OWNER_USER_ID", "u-1")
    monkeypatch.setattr(handlers, "_bq", lambda update: Reader())
    upd = type("U", (), {"effective_chat": type("C", (), {"id": 42})()})()
    text, _ = handlers._fast_answer(upd, route("какой пульс покоя сегодня", "ru"), {})
    assert "<b>44</b>" in text and t("ru", "norm.range", lo="44", hi="48") in text


def test_the_methods_page_describes_the_norms():
    doc = (Path(__file__).resolve().parent.parent / "docs" / "methods.md").read_text(encoding="utf-8")
    assert "## Personal norms" in doc and str(baselines.K) in doc and str(baselines.MIN_DAYS) in doc
    assert str(baselines.WINDOW_DAYS) in doc
