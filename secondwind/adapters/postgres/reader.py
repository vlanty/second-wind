"""Read-only queries for the bot on Postgres (`DataReader`): the BigQuery reader's queries, one by
one, in Postgres SQL. Only the unified views are used, so the bot does not care which sources
are enabled.

Every query reads one user's rows: `user_id = %(uid)s` is in every WHERE / JOIN. Numbers come
back as int / float like from BigQuery (sums of integers are cast back: Postgres returns them
as numeric)."""

from __future__ import annotations

from datetime import date, timedelta

from secondwind.adapters.postgres import connect, ident

# Garmin keeps separate HR zones per sport; running ones go first.
RUN_FIRST = "COALESCE(type, '') LIKE '%%running%%'"
IS_RUN = "COALESCE(type, '') LIKE '%%running%%'"
MAX_WORKOUT_ROWS = 5000   # sport_stats reads every workout of up to two years


class PostgresReader:
    """`DataReader` on Postgres."""

    def __init__(self, url: str, schema: str, user_id: str) -> None:
        if not user_id:
            raise ValueError("user_id is required")
        self.url, self.s, self.user_id = url, ident(schema), user_id

    def _q(self, sql: str, **params) -> list[dict]:
        if "%(uid)s" not in sql:
            raise ValueError("every bot query must filter by user_id = %(uid)s")
        params["uid"] = self.user_id
        with connect(self.url) as conn:
            return [dict(r) for r in conn.execute(sql.replace("{s}", self.s), params).fetchall()]

    def get_last_activity(self) -> dict | None:
        rows = self._q("SELECT * FROM {s}.v_activities WHERE user_id = %(uid)s "
                       "ORDER BY activity_date DESC, start_time DESC LIMIT 1")
        return rows[0] if rows else None

    def get_week_activities(self, weeks_back: int = 0) -> list[dict]:
        today = date.today()
        monday = today - timedelta(days=today.weekday() + weeks_back * 7)
        return self._q("SELECT * FROM {s}.v_activities WHERE user_id = %(uid)s "
                       "AND activity_date BETWEEN %(mon)s AND %(sun)s ORDER BY activity_date, start_time",
                       mon=monday, sun=monday + timedelta(days=6))

    def get_health_last_days(self, days: int = 14) -> list[dict]:
        return self._q("SELECT * FROM {s}.v_daily_health WHERE user_id = %(uid)s AND date >= %(since)s ORDER BY date",
                       since=date.today() - timedelta(days=days))

    def get_load_last_days(self, days: int = 1) -> list[dict]:
        return self._q("SELECT * FROM {s}.v_training_load_daily WHERE user_id = %(uid)s AND date > %(since)s "
                       "ORDER BY date", since=date.today() - timedelta(days=days))

    # ---------- analytics ----------

    RECORD_DISTANCES = (1000, 1609, 5000, 10000, 21098, 42195)

    def get_records(self, since: date) -> list[dict]:
        """Best effort per distance within runs, all-time and since `since`. Efforts faster than
        2:30/km are treated as GPS glitches."""
        dists = ", ".join(map(str, self.RECORD_DISTANCES))
        return self._q(f"""
            WITH s AS (
              SELECT CAST(o.attrs ->> 'distance_m' AS bigint) AS d, a.activity_date, a.name, o.value_num AS secs
              FROM {{s}}.observations o
              JOIN {{s}}.v_activities a ON a.session_id = o.session_id
              WHERE o.user_id = %(uid)s AND a.user_id = %(uid)s AND o.metric = 'workout.best_effort_time'
                AND {IS_RUN.replace("type", "a.type")}
                AND CAST(o.attrs ->> 'distance_m' AS bigint) IN ({dists})),
            ok AS (SELECT * FROM s WHERE secs > 0 AND secs / d * 1000 >= 150),
            best AS (
              SELECT d, 'all' AS span, activity_date, name, secs,
                     ROW_NUMBER() OVER (PARTITION BY d ORDER BY secs) AS rn FROM ok
              UNION ALL
              SELECT d, 'recent', activity_date, name, secs,
                     ROW_NUMBER() OVER (PARTITION BY d ORDER BY secs) FROM ok WHERE activity_date >= %(since)s)
            SELECT d, span, activity_date, name, secs FROM best WHERE rn = 1 ORDER BY d, span""", since=since)

    def get_period(self, start: date, end: date) -> dict:
        """Totals for [start, end]: all activities, running, time in HR zones (Garmin)."""
        zones = ", ".join(f"SUM(o.value_num) FILTER (WHERE o.attrs ->> 'zone' = '{i}') AS z{i}" for i in range(1, 6))
        rows = self._q(f"""
            WITH a AS (
              SELECT *, {IS_RUN} AS is_run
              FROM {{s}}.v_activities
              WHERE user_id = %(uid)s AND activity_date BETWEEN %(start)s AND %(end)s),
            z AS (
              SELECT {zones}
              FROM {{s}}.observations o
              JOIN {{s}}.v_activities w ON w.session_id = o.session_id
              WHERE o.user_id = %(uid)s AND w.user_id = %(uid)s AND o.metric = 'workout.time_in_hr_zone'
                AND w.activity_date BETWEEN %(start)s AND %(end)s)
            SELECT
              COUNT(*) AS n, COUNT(*) FILTER (WHERE is_run) AS runs,
              CAST(SUM(COALESCE(duration_seconds, 0)) AS bigint) AS secs,
              SUM(COALESCE(elevation_gain, 0)) AS elev,
              SUM(COALESCE(training_load, 0)) AS load,
              SUM(CASE WHEN is_run THEN distance_meters ELSE 0 END) / 1000 AS run_km,
              CAST(SUM(CASE WHEN is_run THEN duration_seconds ELSE 0 END) AS bigint) AS run_secs,
              CAST(SUM(CASE WHEN is_run AND avg_heart_rate IS NOT NULL THEN avg_heart_rate * duration_seconds ELSE 0 END)
                   AS double precision)
                / NULLIF(SUM(CASE WHEN is_run AND avg_heart_rate IS NOT NULL THEN duration_seconds ELSE 0 END), 0)
                AS run_hr,
              COALESCE(json_agg(json_build_object('type', type, 'c', 1)), '[]') AS types,
              MAX(z.z1) AS z1, MAX(z.z2) AS z2, MAX(z.z3) AS z3, MAX(z.z4) AS z4, MAX(z.z5) AS z5
            FROM a CROSS JOIN z""", start=start, end=end)
        r = rows[0] if rows else {}
        by_type: dict[str, int] = {}
        for item in r.pop("types", None) or []:
            by_type[item["type"] or "other"] = by_type.get(item["type"] or "other", 0) + 1
        r["by_type"] = by_type
        return r

    def get_weekly_run_km(self, weeks: int = 16) -> list[dict]:
        monday = date.today() - timedelta(days=date.today().weekday())
        return self._q(f"""
            SELECT CAST(w AS date) AS week, COALESCE(SUM(a.distance_meters) / 1000, 0) AS km
            FROM generate_series(CAST(%(monday)s AS date) - INTERVAL '{int(weeks) - 1} weeks', %(monday)s,
                                 INTERVAL '1 week') AS w
            LEFT JOIN {{s}}.v_activities a
              ON a.user_id = %(uid)s AND CAST(date_trunc('week', a.activity_date) AS date) = CAST(w AS date)
             AND {IS_RUN.replace("type", "a.type")}
            GROUP BY w ORDER BY w""", monday=monday)

    def get_load_series(self, days: int = 120) -> list[dict]:
        return self._q("SELECT date, acute_load, chronic_load FROM {s}.v_training_load_daily "
                       "WHERE user_id = %(uid)s AND date > %(since)s ORDER BY date",
                       since=date.today() - timedelta(days=days))

    def get_health_series(self, days: int = 90) -> list[dict]:
        return self._q("SELECT date, hrv_last_night, hrv_baseline_low, hrv_baseline_high, resting_hr "
                       "FROM {s}.v_daily_health WHERE user_id = %(uid)s AND date > %(since)s ORDER BY date",
                       since=date.today() - timedelta(days=days))

    def get_health_period(self, start: date, end: date) -> list[dict]:
        """Daily values for period statistics (average, lowest, highest)."""
        return self._q("SELECT date, resting_hr, hrv_last_night, sleep_seconds, deep_sleep_seconds, sleep_score, "
                       "steps, stress_avg, body_battery_high FROM {s}.v_daily_health "
                       "WHERE user_id = %(uid)s AND date BETWEEN %(start)s AND %(end)s ORDER BY date",
                       start=start, end=end)

    def get_workouts(self, start: date, end: date, sport: str = "all", sort: str = "date",
                     limit: int = 100) -> list[dict]:
        """Workouts in a period for the model's tools (core/tools.py): oldest first, or longest first.
        The workouts tool asks for at most 100; sport_stats reads the whole period."""
        order = {"date": "activity_date, start_time", "distance": "distance_meters DESC NULLS LAST",
                 "duration": "duration_seconds DESC NULLS LAST"}[sort]
        return self._q(f"""
            SELECT activity_date, start_time, sport, type, name, distance_meters, duration_seconds, avg_pace_sec_per_km,
                   avg_heart_rate, max_heart_rate, elevation_gain, training_load, aerobic_te, calories
            FROM {{s}}.v_activities
            WHERE user_id = %(uid)s AND activity_date BETWEEN %(start)s AND %(end)s
              AND (%(sport)s = 'all' OR sport = %(sport)s)
            ORDER BY {order} LIMIT %(lim)s""", start=start, end=end, sport=sport, lim=min(int(limit), MAX_WORKOUT_ROWS) + 1)

    def get_load_period(self, start: date, end: date) -> list[dict]:
        return self._q("SELECT date, daily_load, acute_load, chronic_load, load_ratio, load_ratio_zone "
                       "FROM {s}.v_training_load_daily WHERE user_id = %(uid)s AND date BETWEEN %(start)s AND %(end)s "
                       "ORDER BY date", start=start, end=end)

    def get_norm_inputs(self, start: date, end: date) -> list[dict]:
        """Daily values with their source and method, for personal norms (core/baselines.py)."""
        return self._q("SELECT date, resting_hr, rhr_source, rhr_method, hrv_last_night, hrv_source, hrv_method, "
                       "sleep_seconds, sleep_source, sleep_method FROM {s}.v_daily_health "
                       "WHERE user_id = %(uid)s AND date BETWEEN %(start)s AND %(end)s ORDER BY date",
                       start=start, end=end)

    def get_run_efficiency(self, days: int = 180) -> list[dict]:
        """Per run: metres per heartbeat (speed / HR). Higher = more economical at the same effort."""
        return self._q(f"""
            SELECT activity_date AS date,
                   (distance_meters / duration_seconds * 60) / avg_heart_rate AS m_per_beat
            FROM {{s}}.v_activities
            WHERE user_id = %(uid)s AND {IS_RUN} AND activity_date > %(since)s
              AND distance_meters >= 3000 AND duration_seconds > 0 AND avg_heart_rate >= 90
            ORDER BY activity_date""", since=date.today() - timedelta(days=days))

    def get_athlete_inputs(self) -> dict:
        """Watch HR zones from the latest .FIT, the threshold ~90 days earlier, and the 7-day
        resting HR. Missing parts are None. Running zones are preferred (the coach is a running
        coach), any other activity's zones are the fallback."""
        rows = self._q(f"""
            WITH z AS (
              SELECT activity_date AS zones_date, type AS zones_type, hr_zone_calc, hr_zone_bounds, lthr
              FROM {{s}}.v_activities
              WHERE user_id = %(uid)s AND hr_zone_bounds IS NOT NULL
              ORDER BY {RUN_FIRST} DESC, start_time DESC LIMIT 1),
            old AS (
              SELECT lthr AS lthr_then, activity_date AS lthr_then_date
              FROM {{s}}.v_activities
              WHERE user_id = %(uid)s AND lthr IS NOT NULL AND activity_date <= CAST(%(today)s AS date) - 30
              ORDER BY {RUN_FIRST} DESC, ABS(activity_date - (CAST(%(today)s AS date) - 90)) LIMIT 1),
            r AS (
              SELECT CAST(ROUND(AVG(resting_hr)) AS bigint) AS resting_hr_7d
              FROM {{s}}.v_daily_health
              WHERE user_id = %(uid)s AND date > CAST(%(today)s AS date) - 7 AND resting_hr IS NOT NULL)
            SELECT * FROM r LEFT JOIN z ON TRUE LEFT JOIN old ON TRUE""", today=date.today())
        return rows[0] if rows else {}

    def get_source_status(self) -> list[dict]:
        return self._q("SELECT source, cursor_date, last_success_at, last_status, last_error "
                       "FROM {s}.ingest_state WHERE user_id = %(uid)s ORDER BY source")
