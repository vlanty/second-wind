"""Our recovery time estimate (docs/methods.md). Written before the code."""

from datetime import date, datetime, timedelta, timezone

import pytest

from secondwind.apps.bot import handlers
from secondwind.core.kb import methods_text
from secondwind.core import estimates
from secondwind.core.i18n import t
from secondwind.core.router import route

NOW = datetime(2026, 11, 28, 18, 0, tzinfo=timezone.utc)


def w(hours_ago_end, load, minutes=45):
    end = NOW - timedelta(hours=hours_ago_end)
    return {"start_time": end - timedelta(minutes=minutes), "duration_seconds": minutes * 60, "training_load": load}


def test_one_workout_base_and_what_is_left():
    assert estimates.recovery_base_hours(100) == pytest.approx(26)
    assert estimates.recovery_base_hours(5) == 0                                  # light activity adds nothing
    assert estimates.recovery_base_hours(1000) == estimates.RECOVERY_MAX_H
    r = estimates.recovery(NOW, [w(10, 100)], {})
    assert r.hours == pytest.approx(16)


def test_workouts_add_up_and_are_capped():
    r = estimates.recovery(NOW, [w(30, 160), w(4, 100)], {})
    assert r.hours == pytest.approx((38 - 30) + (26 - 4))
    assert estimates.recovery(NOW, [w(1, 400), w(2, 400)], {}).hours == estimates.RECOVERY_MAX_H


BAD = {"date": NOW.date(), "sleep_score": 50, "hrv_last_night": 40, "hrv_baseline_low": 50, "hrv_baseline_high": 60}
GOOD = {"date": NOW.date(), "sleep_score": 85, "hrv_last_night": 55, "hrv_baseline_low": 50, "hrv_baseline_high": 60}


def test_morning_signals_adjust_what_was_left_from_before_the_night():
    yesterday = [w(22, 100)]                                  # ended 20:00 the day before the morning
    base = estimates.recovery(NOW, yesterday, {}).hours
    assert base == pytest.approx(4)
    assert estimates.recovery(NOW, yesterday, BAD).hours == pytest.approx(base * 1.35)
    assert estimates.recovery(NOW, yesterday, GOOD).hours == pytest.approx(base * 0.9)


def test_a_workout_after_the_night_is_not_adjusted():
    for morning in (BAD, GOOD):
        r = estimates.recovery(NOW, [w(2, 100)], morning)     # today, after waking up
        assert r.hours == pytest.approx(24) and r.factors == []
    r = estimates.recovery(NOW, [w(22, 100), w(2, 100)], GOOD)
    assert r.hours == pytest.approx(4 * 0.9 + 24) and r.factors == ["good_morning"]


def test_the_local_activity_date_decides():
    late = dict(w(19, 100), activity_date=NOW.date())         # 23:00 UTC the day before, but today where the athlete is
    assert estimates.recovery(NOW, [late], BAD).hours == pytest.approx(26 - 19)


def test_an_older_morning_only_covers_workouts_before_it():
    stale = dict(BAD, date=NOW.date() - timedelta(days=1))    # today's night has not synced yet
    r = estimates.recovery(NOW, [w(22, 100)], stale)          # done on the day of that morning, after it
    assert r.hours == pytest.approx(4) and r.factors == []


def test_old_or_missing_data():
    assert estimates.recovery(NOW, [w(200, 300)], {}).hours == 0
    assert estimates.recovery(NOW, [], {}).hours == 0
    r = estimates.recovery(NOW, [{"start_time": None, "duration_seconds": None, "training_load": None}], {})
    assert r.hours == 0


@pytest.mark.parametrize("hours,ru", [(0, "восстановление завершено"), (2, "восстановление завершено"),
                                      (16, "≈ 15 ч"), (17, "≈ 18 ч"), (30, "≈ 30 ч"), (40, "≈ 42 ч"), (60, "≈ 2,5 сут")])
def test_rough_rounding(hours, ru):
    assert estimates.recovery_text(hours, "ru") == ru


def test_it_is_labelled_as_our_estimate_and_shown_with_readiness(monkeypatch):
    class Reader:
        def get_health_last_days(self, days):
            return [{"date": date.today(), "sleep_score": 85, "hrv_last_night": 55, "hrv_baseline_low": 50,
                     "hrv_baseline_high": 60, "stress_avg": 20}]

        def get_load_last_days(self, days):
            return [{"acute_load": 300, "chronic_load": 310, "load_ratio": 0.97, "load_ratio_zone": "optimal"}]

        def get_workouts(self, start, end, sport="all", sort="date", limit=100):
            end_t = datetime.now(timezone.utc) - timedelta(hours=10)
            return [{"start_time": end_t - timedelta(minutes=45), "duration_seconds": 2700, "training_load": 100}]

    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    monkeypatch.setenv("OWNER_USER_ID", "u-1")
    monkeypatch.setattr(handlers, "_bq", lambda update: Reader())
    upd = type("U", (), {"effective_chat": type("C", (), {"id": 42})()})()
    text, _ = handlers._fast_answer(upd, route("готов ли я сегодня к тренировке?", "ru"), {})
    assert t("ru", "est.recovery") in text and "≈ 15 ч" in text and t("ru", "est.label") in text
    assert t("ru", "est.no_recovery") not in text


def test_the_methods_are_documented():
    doc = methods_text("en")
    for needed in ("Readiness", "Training status", "Training load", "Recovery time", "Performance condition",
                   "Heart-rate zones", "Riegel", str(estimates.RECOVERY_PER_LOAD_H), str(estimates.RECOVERY_MAX_H)):
        assert needed in doc, needed
    for k, wgt in estimates.READINESS_WEIGHTS.items():
        assert str(wgt) in doc, k
