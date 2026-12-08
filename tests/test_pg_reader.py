"""The bot's 16 queries on Postgres: the same answers as on BigQuery, worked out by hand on
tests/pg_athlete.py. Run against a real server (see tests/conftest.py)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from pg_athlete import BOUNDS_NOW, SOURCES, T, batch, day
from secondwind.adapters.postgres.reader import PostgresReader
from secondwind.adapters.postgres.schema import migrate
from secondwind.adapters.postgres.writer import PostgresIngestState, PostgresModelWriter


@pytest.fixture
def db(pg_url, pg_schema):
    migrate(pg_url, pg_schema, SOURCES)
    for user in ("u-1", "u-2"):
        PostgresModelWriter(pg_url, pg_schema, user).write(batch(user))
    state = PostgresIngestState(pg_url, pg_schema, "u-1")
    state.record("garmin", day(0), "ok")
    state.record("amazfit", None, "failed", "token expired")
    PostgresIngestState(pg_url, pg_schema, "u-2").record("garmin", day(3), "ok")
    return pg_url, pg_schema


@pytest.fixture
def reader(db):
    return PostgresReader(*db, "u-1")


def _no_decimals(value) -> None:
    """Numbers come back as int / float, never Decimal (the bot does float arithmetic on them)."""
    if isinstance(value, dict):
        for v in value.values():
            _no_decimals(v)
    elif isinstance(value, list):
        for v in value:
            _no_decimals(v)
    else:
        assert not isinstance(value, Decimal), value


def _ids(rows):
    return [r["activity_id"] for r in rows]


# ── v_activities ──────────────────────────────────────────────────────────────
def test_last_activity_is_the_garmin_copy_of_the_duplicated_run(reader):
    a = reader.get_last_activity()
    _no_decimals(a)
    assert a["activity_id"] == "101" and a["source"] == "garmin" and a["also_in"] == ["amazfit"]
    assert a["activity_date"] == day(1) and a["type"] == "running" and a["sport"] == "run"
    assert a["name"] == "Morning run"
    assert a["distance_meters"] == 10000.0 and a["duration_seconds"] == 3000 and a["elapsed_seconds"] == 3100
    assert isinstance(a["duration_seconds"], int) and isinstance(a["distance_meters"], float)
    assert a["avg_heart_rate"] == 150 and a["max_heart_rate"] == 170 and a["calories"] == 700
    assert a["avg_pace_sec_per_km"] == pytest.approx(300.0)
    assert a["training_load"] == 120.0 and a["aerobic_te"] == 3.5 and a["training_effect_label"] == "TEMPO"
    assert a["hr_zone_bounds"] == ",".join(map(str, BOUNDS_NOW)) and a["hr_zone_calc"] == "lthr"
    assert a["lthr"] == 165 and a["fit_max_hr"] == 190 and a["fit_resting_hr"] == 48 and a["zones_date"] == day(1)
    assert isinstance(a["start_time"], datetime) and a["start_time"].utcoffset() == timedelta(0)


def test_week_activities(reader):
    monday = T - timedelta(days=T.weekday())
    expected = {"101": day(1), "102": day(3), "9002": day(2)}
    want = [i for i, d in sorted(expected.items(), key=lambda kv: kv[1]) if monday <= d <= monday + timedelta(6)]
    assert sorted(_ids(reader.get_week_activities())) == sorted(want)


def test_workouts_filter_sort_and_limit(reader):
    rows = reader.get_workouts(day(7), T)
    _no_decimals(rows)
    assert [r["name"] for r in rows] == ["Ride", "Walk", "Morning run"]
    assert [r["name"] for r in reader.get_workouts(day(7), T, sport="run")] == ["Morning run"]
    assert [r["name"] for r in reader.get_workouts(day(7), T, sort="distance")] == ["Ride", "Morning run", "Walk"]
    assert [r["name"] for r in reader.get_workouts(day(7), T, sort="duration")] == ["Ride", "Morning run", "Walk"]
    assert len(reader.get_workouts(day(60), T, limit=1)) == 2          # one more than asked: "there is more"
    assert len(reader.get_workouts(day(60), T, limit=5000)) == len(reader.get_workouts(day(60), T))  # sport_stats reads all
    assert "Not yours" not in [r["name"] for r in reader.get_workouts(day(60), T)]


def test_records_all_time_and_recent(reader):
    rows = reader.get_records(day(30))
    _no_decimals(rows)
    got = [(r["d"], r["span"], r["activity_date"], r["name"], r["secs"]) for r in rows]
    assert got == [(1000, "all", day(1), "Morning run", 240.0), (1000, "recent", day(1), "Morning run", 240.0),
                   (5000, "all", day(40), "Old 5k", 1350.0), (5000, "recent", day(1), "Morning run", 1400.0)]


def test_period_totals(reader):
    p = reader.get_period(day(7), T)
    _no_decimals(p)
    assert p["n"] == 3 and p["runs"] == 1
    assert p["secs"] == 3000 + 1800 + 3600 and p["run_secs"] == 3000
    assert p["elev"] == 250.0 and p["load"] == 200.0 and p["run_km"] == 10.0 and p["run_hr"] == 150.0
    assert p["by_type"] == {"running": 1, "walking": 1, "road_biking": 1}
    assert [p[f"z{i}"] for i in range(1, 6)] == [300.0, 600.0, 900.0, 900.0, 300.0]


def test_period_without_workouts(reader):
    p = reader.get_period(day(30), day(20))
    assert p["n"] == 0 and p["by_type"] == {} and not p["secs"]


def test_weekly_run_km(reader):
    rows = reader.get_weekly_run_km(16)
    _no_decimals(rows)
    monday = T - timedelta(days=T.weekday())
    weeks = [monday - timedelta(weeks=i) for i in range(15, -1, -1)]
    km = {w: 0.0 for w in weeks}
    for d, k in ((day(1), 10.0), (day(40), 5.0)):
        km[d - timedelta(days=d.weekday())] += k
    assert [(r["week"], r["km"]) for r in rows] == [(w, km[w]) for w in weeks]


def test_run_efficiency(reader):
    rows = reader.get_run_efficiency(180)
    assert [r["date"] for r in rows] == [day(40), day(1)]
    assert rows[0]["m_per_beat"] == pytest.approx((5000 / 1350 * 60) / 145)
    assert rows[1]["m_per_beat"] == pytest.approx((10000 / 3000 * 60) / 150)


def test_athlete_inputs(reader):
    a = reader.get_athlete_inputs()
    _no_decimals(a)
    assert a["zones_date"] == day(1) and a["zones_type"] == "running" and a["lthr"] == 165
    assert a["hr_zone_bounds"] == ",".join(map(str, BOUNDS_NOW)) and a["hr_zone_calc"] == "lthr"
    assert a["lthr_then"] == 160 and a["lthr_then_date"] == day(40)
    assert a["resting_hr_7d"] == 53 and isinstance(a["resting_hr_7d"], int)     # (60 + 52 + 48) / 3


# ── v_daily_health ────────────────────────────────────────────────────────────
def test_health_takes_each_group_from_one_source(reader):
    rows = {r["date"]: r for r in reader.get_health_last_days(14)}
    _no_decimals(list(rows.values()))
    assert sorted(rows) == [day(5), day(2), day(1)]
    d1, d2, d5 = rows[day(1)], rows[day(2)], rows[day(5)]
    assert d1["resting_hr"] == 48 and d1["rhr_source"] == "garmin"            # amazfit's 55 loses
    assert d1["sleep_seconds"] == 27000 and d1["sleep_source"] == "garmin"     # amazfit's 25000 loses
    assert d1["hrv_last_night"] == 50 and d1["hrv_status"] == "BALANCED" and d1["steps"] == 10000
    assert d1["sleep_score"] == 80 and d1["vo2max"] == 52.3 and d1["respiration_avg"] == 14.5
    assert d1["sources"] == ["garmin"]
    assert d1["sleep_start"] == datetime.combine(day(2), datetime.min.time()).replace(hour=23)
    assert d1["sleep_end"] == datetime.combine(day(1), datetime.min.time()).replace(hour=7)
    assert d1["sleep_start"].tzinfo is None                                  # local wall-clock time
    assert d2["resting_hr"] == 52 and d2["rhr_source"] == "amazfit" and d2["rhr_method"] == "lowest_30min_mean_24h"
    assert d2["hrv_last_night"] == 55 and d2["steps"] == 8000 and d2["sources"] == ["amazfit", "garmin"]
    assert d2["sleep_start"] is None
    assert d5["resting_hr"] == 60 and d5["sources"] == ["amazfit"] and d5["hrv_last_night"] is None


def test_health_series_period_and_norm_inputs(reader):
    assert [r["date"] for r in reader.get_health_series(90)] == [day(5), day(2), day(1)]
    assert reader.get_health_series(90)[-1]["hrv_baseline_low"] == 45
    period = reader.get_health_period(day(2), day(1))
    assert [(r["date"], r["resting_hr"], r["deep_sleep_seconds"]) for r in period] == [
        (day(2), 52, None), (day(1), 48, 5400)]
    norms = {r["date"]: r for r in reader.get_norm_inputs(day(7), T)}
    assert norms[day(2)]["rhr_source"] == "amazfit" and norms[day(1)]["hrv_method"] == "rmssd_sleep_night_mean"
    assert norms[day(1)]["sleep_method"] == "vendor_sleep_staging"


# ── v_training_load_daily ─────────────────────────────────────────────────────
def test_training_load(reader):
    rows = {r["date"]: r for r in reader.get_load_period(day(40), T)}
    _no_decimals(list(rows.values()))
    assert sorted(rows) == [day(n) for n in range(40, -1, -1)]               # every day since the first load
    today = rows[T]
    assert today["acute_load"] == 200.0 and today["chronic_load"] == 50.0
    assert today["load_ratio"] == 4.0 and today["load_ratio_zone"] == "high"
    assert rows[day(1)]["daily_load"] == 120.0
    first = rows[day(40)]
    assert first["acute_load"] == 60.0 and first["chronic_load"] == 15.0 and first["load_ratio_zone"] is None
    assert rows[day(13)]["chronic_load"] == 15.0 and rows[day(13)]["load_ratio_zone"] == "low"   # 28-day edge
    assert rows[day(12)]["chronic_load"] == 0.0 and rows[day(12)]["load_ratio"] is None


def test_load_columns_for_the_bot(reader):
    last = reader.get_load_last_days(41)[-1]
    assert last["date"] == T and last["load_method"] == "garmin_epoc_load" and last["activities"] == 0
    assert last["focus_low_aerobic_28d"] == 80.0 and last["focus_high_aerobic_28d"] == 120.0
    assert last["focus_anaerobic_28d"] == 0.0 and last["last_activity_date"] == day(1)
    assert last["vo2max"] == 52.3 and last["vo2max_28d_ago"] is None
    series = reader.get_load_series(120)
    assert len(series) == 41 and set(series[0]) == {"date", "acute_load", "chronic_load"}


# ── ingest_state ──────────────────────────────────────────────────────────────
def test_source_status(reader):
    rows = reader.get_source_status()
    assert [(r["source"], r["cursor_date"], r["last_status"], r["last_error"]) for r in rows] == [
        ("amazfit", None, "failed", "token expired"), ("garmin", day(0), "ok", None)]
    assert rows[1]["last_success_at"] is not None and rows[0]["last_success_at"] is None


# ── one user only ─────────────────────────────────────────────────────────────
READ_CALLS = [
    ("get_last_activity", ()), ("get_week_activities", ()), ("get_health_last_days", ()),
    ("get_load_last_days", (60,)), ("get_records", (date(2000, 1, 1),)), ("get_period", (day(60), T)),
    ("get_weekly_run_km", ()), ("get_load_series", ()), ("get_health_series", ()),
    ("get_health_period", (day(60), T)), ("get_workouts", (day(60), T)), ("get_load_period", (day(60), T)),
    ("get_norm_inputs", (day(60), T)), ("get_run_efficiency", ()), ("get_athlete_inputs", ()),
    ("get_source_status", ()),
]


def test_every_port_method_is_covered():
    from secondwind.core.ports import DataReader
    port = {n for n in vars(DataReader) if n.startswith("get_")}
    assert {n for n, _ in READ_CALLS} == port


@pytest.mark.parametrize("method,args", READ_CALLS)
def test_another_users_data_never_shows(db, method, args):
    other = getattr(PostgresReader(*db, "u-2"), method)(*args)
    mine = getattr(PostgresReader(*db, "u-1"), method)(*args)
    text = repr(mine)
    assert "99999" not in text and "Not yours" not in text and "999.0" not in text
    if method == "get_last_activity":
        assert other["name"] == "Not yours" and other["also_in"] == []
    if method == "get_source_status":
        assert [r["source"] for r in other] == ["garmin"]


def test_every_query_filters_by_user(db):
    """Like the BigQuery reader: a query without the user filter is refused before it runs."""
    r = PostgresReader(*db, "u-1")
    with pytest.raises(ValueError):
        r._q("SELECT 1")
    with pytest.raises(ValueError):
        PostgresReader(*db, "")
