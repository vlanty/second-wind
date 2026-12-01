"""A small made-up dataset for the Postgres tests: what each bot query must return on it is
worked out by hand in tests/test_pg_reader.py.

User u-1 has two sources, garmin first. The same morning run comes from both (the garmin one
must win), amazfit alone has a walk and some resting HR, and u-2 has a run that u-1 must never see.
Dates are relative to today, like the bot's queries.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from secondwind.apps.collector.sources.garmin_model import activity_to_model, health_to_model
from secondwind.core.observations import ModelBatch, observation

SOURCES = ["garmin", "amazfit"]
T = date.today()


def day(n: int) -> date:
    """n days ago."""
    return T - timedelta(days=n)


def _gmt(n: int, hour: int, minute: int = 0) -> str:
    return f"{day(n).isoformat()} {hour:02d}:{minute:02d}:00"


def _ms(n: int, hour: int) -> int:
    return int(datetime.combine(day(n), time(hour), tzinfo=timezone.utc).timestamp() * 1000)


def _activity(aid: int, n: int, type_key: str, name: str, **fields) -> dict:
    return {"activityId": aid, "startTimeGMT": _gmt(n, 6), "startTimeLocal": _gmt(n, 7),
            "activityType": {"typeKey": type_key}, "activityName": name, **fields}


MORNING_RUN = _activity(
    101, 1, "running", "Morning run", distance=10000, movingDuration=3000, elapsedDuration=3100, elevationGain=50,
    averageHR=150, maxHR=170, calories=700, aerobicTrainingEffect=3.5, anaerobicTrainingEffect=1.0,
    trainingEffectLabel="TEMPO", activityTrainingLoad=120, fastestSplit_1000=240, fastestSplit_5000=1400,
    hrTimeInZone_1=300, hrTimeInZone_2=600, hrTimeInZone_3=900, hrTimeInZone_4=900, hrTimeInZone_5=300)
RIDE = _activity(
    102, 3, "road_biking", "Ride", distance=30000, movingDuration=3600, elapsedDuration=3700, elevationGain=200,
    averageHR=130, maxHR=150, calories=800, aerobicTrainingEffect=2.5, anaerobicTrainingEffect=0.0,
    trainingEffectLabel="AEROBIC_BASE", activityTrainingLoad=80)
OLD_RUN = _activity(
    103, 40, "running", "Old 5k", distance=5000, movingDuration=1350, elapsedDuration=1400, elevationGain=10,
    averageHR=145, maxHR=165, calories=350, aerobicTrainingEffect=3.0, trainingEffectLabel="TEMPO",
    activityTrainingLoad=60, fastestSplit_1000=250, fastestSplit_5000=1350)
OTHER_USERS_RUN = _activity(201, 1, "running", "Not yours", distance=99999, movingDuration=9999,
                            averageHR=160, activityTrainingLoad=999)

BOUNDS_NOW = [100, 120, 140, 160, 175, 190]
BOUNDS_OLD = [98, 118, 138, 155, 170, 188]


def _zones(user: str, session: str, n: int, bounds: list[int], lthr: int) -> dict:
    return {"user_id": user, "valid_from": day(n).isoformat(), "source": "garmin", "method": "lthr",
            "zone_count": len(bounds) - 1, "bounds": bounds, "anchor_lthr": lthr, "anchor_hr_max": 190,
            "anchor_hr_rest": 48, "session_id": session, "ingested_at": datetime.now(timezone.utc).isoformat()}


def _health(n: int, *, sleep=None, hrv=None, summary=None, vo2max=None) -> dict:
    return {k: v for k, v in (("sleep", sleep), ("hrv", hrv), ("summary", summary), ("vo2max", vo2max)) if v}


def _amazfit(user: str, n: int, metric: str, method: str, value, unit: str, session: str | None = None) -> dict:
    return observation(user_id=user, source="amazfit", metric=metric, method=method, value=value, unit=unit,
                       local_date=day(n), session_id=session, granularity="session" if session else "daily")


def batch(user: str = "u-1") -> ModelBatch:
    out = ModelBatch()

    def add(b: ModelBatch) -> None:
        out.observations += b.observations
        out.sessions += b.sessions
        out.hr_zones += b.hr_zones

    if user == "u-2":
        add(activity_to_model(user, OTHER_USERS_RUN))
        return out

    add(activity_to_model(user, MORNING_RUN, fit_ref="file:///data/raw/users/u-1/garmin/fit/101.fit"))
    add(activity_to_model(user, RIDE))
    add(activity_to_model(user, OLD_RUN))
    out.hr_zones += [_zones(user, "garmin:workout:101", 1, BOUNDS_NOW, 165),
                     _zones(user, "garmin:workout:103", 40, BOUNDS_OLD, 160)]

    add(health_to_model(user, day(1).isoformat(), _health(
        1,
        sleep={"id": 5001, "sleepTimeSeconds": 27000, "deepSleepSeconds": 5400, "lightSleepSeconds": 14400,
               "remSleepSeconds": 5400, "awakeSleepSeconds": 1800, "sleepScores": {"overall": {"value": 80}},
               "sleepStartTimestampGMT": _ms(2, 22), "sleepEndTimestampGMT": _ms(1, 6),
               "sleepStartTimestampLocal": _ms(2, 23)},
        hrv={"lastNightAvg": 50, "weeklyAvg": 52, "lastNight5MinHigh": 70,
             "baseline": {"balancedLow": 45, "balancedUpper": 60}, "status": "BALANCED"},
        summary={"heartRate": {"restingValue": 48}, "stress": {"avgLevel": 30},
                 "bodyBattery": {"maxValue": 90, "minValue": 20}, "movement": {"steps": {"value": 10000}},
                 "calories": {"burnedActive": 600}, "respiration": {"avgValue": 14.5}},
        vo2max={"generic": {"vo2MaxPreciseValue": 52.3}})))
    add(health_to_model(user, day(2).isoformat(), _health(
        2, hrv={"lastNightAvg": 55, "baseline": {"balancedLow": 45, "balancedUpper": 60}},
        summary={"movement": {"steps": {"value": 8000}}})))

    # amazfit: the same morning run two minutes later (a duplicate) ...
    dup = "amazfit:workout:9001"
    out.sessions.append({"session_id": dup, "user_id": user, "kind": "workout", "source": "amazfit",
                         "vendor_id": "9001", "start_ts": f"{day(1).isoformat()}T06:02:00+00:00",
                         "local_date": day(1).isoformat(), "sport": "run", "sport_vendor": "running",
                         "name": "Run", "ingested_at": datetime.now(timezone.utc).isoformat()})
    out.observations += [_amazfit(user, 1, "workout.duration.moving", "session_summary", 3050, "s", dup),
                         _amazfit(user, 1, "workout.distance", "session_summary", 10100, "m", dup),
                         _amazfit(user, 1, "workout.hr.mean", "session_summary", 152, "/min", dup)]
    # ... a walk only amazfit has ...
    walk = "amazfit:workout:9002"
    out.sessions.append({"session_id": walk, "user_id": user, "kind": "workout", "source": "amazfit",
                         "vendor_id": "9002", "start_ts": f"{day(2).isoformat()}T17:00:00+00:00",
                         "local_date": day(2).isoformat(), "sport": "walk", "sport_vendor": "walking",
                         "name": "Walk", "ingested_at": datetime.now(timezone.utc).isoformat()})
    out.observations += [_amazfit(user, 2, "workout.duration.moving", "session_summary", 1800, "s", walk),
                         _amazfit(user, 2, "workout.distance", "session_summary", 3000, "m", walk),
                         _amazfit(user, 2, "workout.hr.mean", "session_summary", 100, "/min", walk)]
    # ... and resting HR: it loses to garmin on day 1, is the only one on days 2 and 5.
    rhr = "lowest_30min_mean_24h"
    out.observations += [_amazfit(user, 1, "heart.resting", rhr, 55, "/min"),
                         _amazfit(user, 1, "sleep.duration.total", "vendor_sleep_staging", 25000, "s"),
                         _amazfit(user, 2, "heart.resting", rhr, 52, "/min"),
                         _amazfit(user, 5, "heart.resting", rhr, 60, "/min")]
    return out
