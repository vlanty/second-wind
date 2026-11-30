"""A made-up athlete for measuring a model without anyone's real health data (scripts/eval_tools.py).

`SyntheticReader` answers the `DataReader` queries with the same numbers on every run for the same
day: about a year of runs, rides, swims and nights. Nothing here describes a real person.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

DAYS = 400


def _wave(day: date, period: int, size: float) -> float:
    """A repeatable ups-and-downs value in [-size, size]."""
    x = (day.toordinal() % period) / period
    return size * (4 * abs(x - 0.5) - 1)


# weekday -> (sport, type, name, km, minutes, average heart rate)
WEEK = {1: ("run", "running", "Easy run", 8.0, 48, 138), 2: ("swim", "lap_swimming", "Pool swim", 1.5, 35, 125),
        3: ("run", "running", "Intervals", 10.0, 52, 158), 5: ("bike", "road_biking", "Bike ride", 35.0, 85, 132),
        6: ("run", "running", "Long run", 18.0, 112, 145)}


class SyntheticReader:
    def __init__(self, today: date) -> None:
        self.today = today
        self.first = today - timedelta(days=DAYS)
        self._activities = [a for d in self._days(self.first, today) if (a := self._activity(d))]

    def _days(self, start: date, end: date) -> list[date]:
        start, end = max(start, self.first), min(end, self.today)
        return [start + timedelta(days=i) for i in range((end - start).days + 1)]

    def _activity(self, d: date) -> dict | None:
        if d.weekday() not in WEEK:
            return None
        sport, type_, name, km, minutes, hr = WEEK[d.weekday()]
        factor = 1 + _wave(d, 91, 0.2)
        meters, seconds = round(km * factor * 1000), round(minutes * factor * 60)
        return {"session_id": f"s-{d.isoformat()}", "activity_date": d,
                "start_time": datetime(d.year, d.month, d.day, 7, 0, tzinfo=timezone.utc),
                "sport": sport, "type": type_, "name": name, "distance_meters": meters, "duration_seconds": seconds,
                "avg_pace_sec_per_km": round(seconds / meters * 1000), "avg_heart_rate": hr, "max_heart_rate": hr + 22,
                "elevation_gain": round(meters / 150), "training_load": round(minutes * factor * (hr - 90) / 30),
                "aerobic_te": 3.0, "calories": round(seconds / 6)}

    def _health(self, d: date) -> dict:
        sleep = round((7.2 + _wave(d, 11, 1.1)) * 3600)
        hrv = round(62 + _wave(d, 17, 11))
        return {"date": d, "resting_hr": round(47 + _wave(d, 23, 4)), "hrv_last_night": hrv, "hrv_weekly_avg": 62,
                "hrv_baseline_low": 55, "hrv_baseline_high": 70, "hrv_status": "balanced" if hrv >= 55 else "unbalanced",
                "sleep_seconds": sleep, "deep_sleep_seconds": round(sleep * 0.18),
                "light_sleep_seconds": round(sleep * 0.55), "rem_sleep_seconds": round(sleep * 0.22),
                "awake_seconds": round(sleep * 0.05), "sleep_score": round(78 + _wave(d, 13, 12)),
                "steps": round(9000 + _wave(d, 9, 3500)), "stress_avg": round(30 + _wave(d, 19, 9)),
                "body_battery_high": round(82 + _wave(d, 7, 12)), "body_battery_low": 25}

    def _load(self, d: date) -> dict:
        def mean(days: int) -> float:
            return sum(a["training_load"] for a in self._between(d - timedelta(days=days - 1), d)) / days
        acute, chronic = mean(7), mean(28)
        ratio = round(acute / chronic, 2) if chronic else None
        return {"date": d, "daily_load": sum(a["training_load"] for a in self._between(d, d)),
                "acute_load": round(acute * 7), "chronic_load": round(chronic * 7), "load_ratio": ratio,
                "load_ratio_zone": None if ratio is None else "optimal" if 0.8 <= ratio <= 1.3 else "outside"}

    def _between(self, start: date, end: date) -> list[dict]:
        return [dict(a) for a in self._activities if start <= a["activity_date"] <= end]

    # ---------- DataReader ----------

    def get_last_activity(self) -> dict | None:
        return dict(self._activities[-1]) if self._activities else None

    def get_week_activities(self, weeks_back: int = 0) -> list[dict]:
        monday = self.today - timedelta(days=self.today.weekday() + weeks_back * 7)
        return self._between(monday, monday + timedelta(days=6))

    def get_health_last_days(self, days: int = 14) -> list[dict]:
        return [self._health(d) for d in self._days(self.today - timedelta(days=days), self.today)]

    def get_load_last_days(self, days: int = 1) -> list[dict]:
        return [self._load(d) for d in self._days(self.today - timedelta(days=days - 1), self.today)]

    def get_records(self, since: date) -> list[dict]:
        return [{"d": d, "span": span, "activity_date": self.today - timedelta(days=ago), "name": "Race",
                 "secs": round(d / 1000 * pace)}
                for d, pace in ((1000, 225), (5000, 252), (10000, 264), (21098, 281))
                for span, ago in (("all", 220), ("recent", 45))]

    def get_period(self, start: date, end: date) -> dict:
        acts = self._between(start, end)
        runs = [a for a in acts if a["sport"] == "run"]
        by_type: dict[str, int] = {}
        for a in acts:
            by_type[a["type"]] = by_type.get(a["type"], 0) + 1
        secs = sum(a["duration_seconds"] for a in acts)
        run_secs = sum(a["duration_seconds"] for a in runs)
        return {"n": len(acts), "runs": len(runs), "secs": secs, "elev": sum(a["elevation_gain"] for a in acts),
                "load": sum(a["training_load"] for a in acts),
                "run_km": sum(a["distance_meters"] for a in runs) / 1000, "run_secs": run_secs,
                "run_hr": (sum(a["avg_heart_rate"] * a["duration_seconds"] for a in runs) / run_secs
                           if run_secs else None),
                **{f"z{i}": round(secs * share) for i, share in enumerate((0.15, 0.5, 0.2, 0.1, 0.05), 1)},
                "by_type": by_type}

    def get_weekly_run_km(self, weeks: int = 16) -> list[dict]:
        monday = self.today - timedelta(days=self.today.weekday())
        starts = [monday - timedelta(weeks=i) for i in range(weeks - 1, -1, -1)]
        return [{"week": w, "km": self.get_period(w, w + timedelta(days=6))["run_km"]} for w in starts]

    def get_load_series(self, days: int = 120) -> list[dict]:
        return self.get_load_last_days(days)

    def get_health_series(self, days: int = 90) -> list[dict]:
        return self.get_health_last_days(days - 1)

    def get_health_period(self, start: date, end: date) -> list[dict]:
        return [self._health(d) for d in self._days(start, end)]

    def get_workouts(self, start: date, end: date, sport: str = "all", sort: str = "date",
                     limit: int = 100) -> list[dict]:
        rows = [a for a in self._between(start, end) if sport in ("all", a["sport"])]
        if sort != "date":
            key = "distance_meters" if sort == "distance" else "duration_seconds"
            rows.sort(key=lambda a: a[key], reverse=True)
        for a in rows:
            a.pop("session_id")
        return rows[:limit + 1]

    def get_load_period(self, start: date, end: date) -> list[dict]:
        return [self._load(d) for d in self._days(start, end)]

    def get_norm_inputs(self, start: date, end: date) -> list[dict]:
        return [{**{k: h[k] for k in ("date", "resting_hr", "hrv_last_night", "sleep_seconds")},
                 **{f"{m}_source": "synthetic" for m in ("rhr", "hrv", "sleep")},
                 **{f"{m}_method": "synthetic" for m in ("rhr", "hrv", "sleep")}}
                for h in self.get_health_period(start, end)]

    def get_run_efficiency(self, days: int = 180) -> list[dict]:
        return [{"date": a["activity_date"],
                 "m_per_beat": a["distance_meters"] / a["duration_seconds"] * 60 / a["avg_heart_rate"]}
                for a in self._between(self.today - timedelta(days=days), self.today) if a["sport"] == "run"]

    def get_athlete_inputs(self) -> dict:
        return {"resting_hr_7d": 47, "zones_date": self.today - timedelta(days=3), "zones_type": "running",
                "hr_zone_calc": "lthr", "hr_zone_bounds": [110, 132, 148, 161, 172], "lthr": 168,
                "lthr_then": 165, "lthr_then_date": self.today - timedelta(days=90)}

    def get_source_status(self) -> list[dict]:
        now = datetime(self.today.year, self.today.month, self.today.day, 5, 0, tzinfo=timezone.utc)
        return [{"source": "garmin", "cursor_date": self.today, "last_success_at": now, "last_status": "ok",
                 "last_error": None}]
