"""Tables and bot views in Postgres, from the same schema files and metric registry as BigQuery.

`migrate()` is safe to run on every start: it creates what is missing, adds new columns and
rebuilds the views (they depend on the source priority), and never drops a table or a column.
The views follow terraform/modules/secondwind/sql/*.sql line by line, in Postgres SQL.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from secondwind.adapters.postgres import connect, ident
from secondwind.core.registry import registry

SCHEMAS_DIR = Path(__file__).resolve().parents[2] / "contracts" / "schemas"

PG_TYPES = {"STRING": "text", "INT64": "bigint", "FLOAT64": "double precision", "BOOL": "boolean",
            "DATE": "date", "TIMESTAMP": "timestamptz", "JSON": "jsonb"}

# Upsert keys (the BigQuery writer's MERGE keys) and the indexes the bot's queries use.
TABLES: dict[str, dict] = {
    "observations": {"key": ("observation_id",), "index": [("user_id", "metric", "local_date"), ("session_id",)]},
    "sessions": {"key": ("session_id",), "index": [("user_id", "kind", "local_date")]},
    "hr_zones": {"key": ("user_id", "session_id", "source", "method"), "index": []},
    "raw_payloads": {"key": ("object_path",), "index": [("user_id", "source")]},
    "ingest_state": {"key": ("user_id", "source"), "index": []},
    "streams": {"key": None, "index": [("user_id", "session_id")]},
    "laps": {"key": None, "index": [("user_id", "session_id")]},
    "sleep_stages": {"key": None, "index": [("user_id", "session_id")]},
    "devices": {"key": None, "index": [("user_id",)]},
    "user_events": {"key": None, "index": [("user_id",)]},
    "baselines": {"key": None, "index": [("user_id", "metric", "as_of")]},
    "registry_entries": {"key": None, "index": [("kind",)]},
}

# Bot state (Firestore in Google Cloud): one row per user / goal / month / answer.
STATE_DDL = """
CREATE TABLE IF NOT EXISTS {s}.bot_users (user_id text PRIMARY KEY, doc jsonb NOT NULL DEFAULT '{{}}');
CREATE TABLE IF NOT EXISTS {s}.bot_goals (user_id text PRIMARY KEY, goal jsonb NOT NULL);
CREATE TABLE IF NOT EXISTS {s}.bot_usage (
  user_id text NOT NULL, month text NOT NULL, calls bigint NOT NULL DEFAULT 0,
  input_tokens bigint NOT NULL DEFAULT 0, output_tokens bigint NOT NULL DEFAULT 0,
  cost_usd double precision NOT NULL DEFAULT 0, PRIMARY KEY (user_id, month));
CREATE TABLE IF NOT EXISTS {s}.bot_dialog (
  id bigserial PRIMARY KEY, user_id text NOT NULL, at text NOT NULL, entry jsonb NOT NULL);
CREATE INDEX IF NOT EXISTS bot_dialog_user ON {s}.bot_dialog (user_id, at);
CREATE TABLE IF NOT EXISTS {s}.bot_answers (
  user_id text NOT NULL, key text NOT NULL, text text NOT NULL, at timestamptz NOT NULL,
  seq bigserial, PRIMARY KEY (user_id, key));
CREATE TABLE IF NOT EXISTS {s}.bot_snapshots (user_id text PRIMARY KEY, snapshot jsonb NOT NULL);
CREATE TABLE IF NOT EXISTS {s}.bot_identities (key text PRIMARY KEY, user_id text NOT NULL);
"""

VIEWS = ("v_daily_health", "v_activities", "v_training_load_daily")
_SOURCE = re.compile(r"^[a-z][a-z0-9_]{0,40}$")
_LOCK = 72_5310_0001          # pg_advisory_xact_lock key: one migration at a time (bot and collector start together)


def table_fields(table: str) -> list[dict]:
    return json.loads((SCHEMAS_DIR / f"{table}.json").read_text(encoding="utf-8"))


def _column(f: dict) -> str:
    pg = PG_TYPES[f["type"]] + ("[]" if f.get("mode") == "REPEATED" else "")
    return f'"{f["name"]}" {pg}'


def table_ddl(s: str, table: str) -> str:
    fields = table_fields(table)
    lines = [f"  {_column(f)}{' NOT NULL' if f.get('mode') == 'REQUIRED' else ''}" for f in fields]
    return f"CREATE TABLE IF NOT EXISTS {ident(s)}.{ident(table)} (\n" + ",\n".join(lines) + "\n)"


def priority_sql(sources: list[str]) -> str:
    """Source rank: the install's sources in order, then our own calculations, then anything else."""
    names = [*sources, "calculated"]
    for n in names:
        if not _SOURCE.match(n):
            raise ValueError(f"not a valid source name: {n!r}")
    whens = " ".join(f"WHEN '{n}' THEN {i}" for i, n in enumerate(names))
    return f"CASE source {whens} ELSE 999 END"


# ── views ─────────────────────────────────────────────────────────────────────
def _metric_columns(rows: list[dict], column_key: str, alias: str = "") -> list[str]:
    """`MAX(...) FILTER (WHERE metric = ...)` per registry metric, typed like the BigQuery column."""
    a = f"{alias}." if alias else ""
    out = []
    for m in rows:
        col, code = m[column_key], m["code"]
        if m["value_type"] == "text":
            out.append(f"MAX({a}value_text) FILTER (WHERE {a}metric = '{code}') AS {col}")
        elif m["column_type"] == "INT64":
            out.append(f"CAST(ROUND(CAST(MAX({a}value_num) FILTER (WHERE {a}metric = '{code}') AS numeric)) "
                       f"AS bigint) AS {col}")
        else:
            out.append(f"CAST(MAX({a}value_num) FILTER (WHERE {a}metric = '{code}') AS double precision) AS {col}")
    return out


def _registry_rows() -> tuple[list[dict], list[str], dict[str, str], list[dict]]:
    metrics = list(registry().metrics.values())
    daily = [m for m in metrics if m.get("daily_column")]
    groups = list(dict.fromkeys(m["group"] for m in daily))
    lead = {g: next(m["code"] for m in daily if m["group"] == g) for g in groups}
    workout = [m for m in metrics if m.get("workout_column")]
    return daily, groups, lead, workout


def daily_health_sql(s: str, sources: list[str]) -> str:
    daily, groups, lead, _ = _registry_rows()
    t, prio = ident(s), priority_sql(sources)
    grp = "\n".join(f"      WHEN '{m['code']}' THEN '{m['group']}'" for m in daily)
    codes = ", ".join(f"'{m['code']}'" for m in daily)
    cols = ",\n    ".join(_metric_columns(daily, "daily_column"))
    group_cols = ",\n    ".join(
        f"MAX(source) FILTER (WHERE grp = '{g}') AS {g}_source,\n"
        f"    MAX(method) FILTER (WHERE metric = '{lead[g]}') AS {g}_method" for g in groups)
    out_cols = ", ".join(f"d.{m['daily_column']}" for m in daily) + ", " + ", ".join(
        f"d.{g}_source, d.{g}_method" for g in groups)
    return f"""
WITH o AS (
  SELECT
    user_id, local_date, source, metric, method, value_num, value_text,
    CASE metric
{grp}
    END AS grp,
    {prio} AS _rank,
    ROW_NUMBER() OVER (PARTITION BY user_id, local_date, source, metric
                       ORDER BY as_of_ts DESC NULLS LAST, ingested_at DESC) AS _rn
  FROM {t}.observations
  WHERE session_id IS NULL
    AND metric IN ({codes})
),
best AS (
  SELECT DISTINCT ON (user_id, local_date, grp) user_id, local_date, grp, source
  FROM o
  WHERE _rn = 1
  ORDER BY user_id, local_date, grp, _rank, source
),
pick AS (
  SELECT o.* FROM o JOIN best USING (user_id, local_date, grp, source) WHERE o._rn = 1
),
sleep AS (
  SELECT DISTINCT ON (user_id, local_date) user_id, local_date,
         (start_ts AT TIME ZONE 'UTC') + make_interval(mins => CAST(COALESCE(tz_offset_min, 0) AS int)) AS sleep_start,
         (end_ts AT TIME ZONE 'UTC') + make_interval(mins => CAST(COALESCE(tz_offset_min, 0) AS int)) AS sleep_end
  FROM {t}.sessions
  WHERE kind = 'sleep'
  ORDER BY user_id, local_date, {prio}, COALESCE(is_main, FALSE) DESC, end_ts DESC NULLS LAST
),
days AS (
  SELECT user_id, local_date,
    {cols},
    {group_cols},
    array_agg(DISTINCT source ORDER BY source) AS sources
  FROM pick
  GROUP BY user_id, local_date
)
SELECT
  COALESCE(d.user_id, s.user_id) AS user_id,
  COALESCE(d.local_date, s.local_date) AS date,
  s.sleep_start,
  s.sleep_end,
  {out_cols},
  COALESCE(d.sources, ARRAY[]::text[]) AS sources
FROM days d
FULL OUTER JOIN sleep s ON s.user_id = d.user_id AND s.local_date = d.local_date
"""


def activities_sql(s: str, sources: list[str]) -> str:
    _, _, _, workout = _registry_rows()
    t, prio = ident(s), priority_sql(sources)
    cols = ",\n    ".join(_metric_columns(workout, "workout_column", "o"))
    m_cols = ", ".join(f"m.{m['workout_column']}" for m in workout)
    a_cols = ("user_id, session_id, activity_id, source, activity_date, start_time, name, type, sport, device_id, "
              + ", ".join(m["workout_column"] for m in workout)
              + ", hr_zone_calc, hr_zone_bounds, lthr, fit_max_hr, fit_resting_hr, zones_date")
    return f"""
WITH m AS (
  SELECT
    {cols},
    o.session_id
  FROM {t}.observations o
  JOIN {t}.sessions s ON s.session_id = o.session_id AND s.source = o.source
  WHERE s.kind = 'workout'
    AND (o.metric != 'workout.load' OR o.method = 'garmin_epoc_load')
  GROUP BY o.session_id
),
z AS (
  SELECT DISTINCT ON (session_id) session_id, method, bounds, anchor_lthr, anchor_hr_max, anchor_hr_rest, valid_from
  FROM {t}.hr_zones
  WHERE session_id IS NOT NULL
  ORDER BY session_id, ingested_at DESC
),
a AS (
  SELECT
    s.user_id, s.session_id, s.vendor_id AS activity_id, s.source, s.local_date AS activity_date,
    s.start_ts AS start_time, s.name, s.sport_vendor AS type, s.sport, s.device_id,
    {m_cols},
    z.method AS hr_zone_calc,
    array_to_string(z.bounds, ',') AS hr_zone_bounds,
    z.anchor_lthr AS lthr, z.anchor_hr_max AS fit_max_hr, z.anchor_hr_rest AS fit_resting_hr,
    z.valid_from AS zones_date,
    {prio} AS _rank
  FROM {t}.sessions s
  LEFT JOIN m ON m.session_id = s.session_id
  LEFT JOIN z ON z.session_id = s.session_id
  WHERE s.kind = 'workout'
),
pairs AS (
  SELECT
    x.session_id AS xid, y.source AS ys,
    (y._rank < x._rank OR (y._rank = x._rank AND y.source < x.source)) AS y_wins
  FROM a AS x
  JOIN a AS y
    ON x.user_id = y.user_id
   AND x.source != y.source
   AND y.activity_date BETWEEN x.activity_date - 1 AND x.activity_date + 1
   AND ABS(EXTRACT(EPOCH FROM x.start_time - y.start_time)) <= 300
   AND (
         ABS(COALESCE(x.duration_seconds, 0) - COALESCE(y.duration_seconds, 0))
           <= 0.1 * GREATEST(COALESCE(x.duration_seconds, 0), COALESCE(y.duration_seconds, 0))
      OR ABS(x.elapsed_seconds - y.elapsed_seconds) <= 0.1 * GREATEST(x.elapsed_seconds, y.elapsed_seconds)
   )
),
agg AS (
  SELECT xid, bool_or(y_wins) AS beaten, array_agg(DISTINCT ys ORDER BY ys) AS also_in
  FROM pairs
  GROUP BY xid
)
SELECT {", ".join(f"a.{c.strip()}" for c in a_cols.split(","))}, COALESCE(agg.also_in, ARRAY[]::text[]) AS also_in
FROM a
LEFT JOIN agg ON agg.xid = a.session_id
WHERE NOT COALESCE(agg.beaten, FALSE)
"""


def training_load_sql(s: str) -> str:
    t = ident(s)
    w7 = "PARTITION BY user_id ORDER BY d RANGE BETWEEN INTERVAL '6 days' PRECEDING AND CURRENT ROW"
    w28 = "PARTITION BY user_id ORDER BY d RANGE BETWEEN INTERVAL '27 days' PRECEDING AND CURRENT ROW"
    return f"""
WITH acts AS (
  SELECT
    user_id,
    activity_date AS d,
    training_load AS load,
    CASE
      WHEN training_effect_label IN ('RECOVERY', 'AEROBIC_BASE') THEN 'low_aerobic'
      WHEN training_effect_label IN ('TEMPO', 'LACTATE_THRESHOLD', 'VO2MAX') THEN 'high_aerobic'
      WHEN training_effect_label IN ('ANAEROBIC_CAPACITY', 'SPEED', 'SPRINT') THEN 'anaerobic'
      WHEN COALESCE(anaerobic_te, 0) >= 2 AND COALESCE(anaerobic_te, 0) >= COALESCE(aerobic_te, 0) THEN 'anaerobic'
      WHEN COALESCE(aerobic_te, 0) >= 3 THEN 'high_aerobic'
      ELSE 'low_aerobic'
    END AS focus
  FROM {t}.v_activities
  WHERE training_load IS NOT NULL
),
days AS (
  SELECT u.user_id, CAST(g AS date) AS d
  FROM (SELECT user_id, MIN(d) AS first_d FROM acts GROUP BY user_id) AS u,
       generate_series(u.first_d, CAST(now() AT TIME ZONE 'UTC' AS date), INTERVAL '1 day') AS g
),
daily AS (
  SELECT
    days.user_id,
    days.d,
    COALESCE(SUM(acts.load), 0) AS load,
    COALESCE(SUM(acts.load) FILTER (WHERE acts.focus = 'low_aerobic'), 0) AS low_aerobic,
    COALESCE(SUM(acts.load) FILTER (WHERE acts.focus = 'high_aerobic'), 0) AS high_aerobic,
    COALESCE(SUM(acts.load) FILTER (WHERE acts.focus = 'anaerobic'), 0) AS anaerobic,
    COUNT(acts.d) AS activities
  FROM days
  LEFT JOIN acts ON acts.user_id IS NOT DISTINCT FROM days.user_id AND acts.d = days.d
  GROUP BY days.user_id, days.d
),
vo2 AS (
  SELECT user_id, date AS d, vo2max FROM {t}.v_daily_health WHERE vo2max IS NOT NULL
),
win AS (
  SELECT
    user_id,
    d,
    load AS daily_load,
    activities,
    SUM(load) OVER w7 AS acute_load,
    SUM(load) OVER w28 / 4 AS chronic_load,
    SUM(low_aerobic) OVER w28 AS focus_low_aerobic_28d,
    SUM(high_aerobic) OVER w28 AS focus_high_aerobic_28d,
    SUM(anaerobic) OVER w28 AS focus_anaerobic_28d,
    COUNT(*) OVER w28 AS history_days,
    MAX(CASE WHEN activities > 0 THEN d END) OVER (PARTITION BY user_id ORDER BY d
                                                  ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS last_activity_date
  FROM daily
  WINDOW
    w7 AS ({w7}),
    w28 AS ({w28})
)
SELECT
  win.user_id,
  win.d AS date,
  'garmin_epoc_load' AS load_method,
  daily_load,
  activities,
  acute_load,
  chronic_load,
  acute_load / NULLIF(chronic_load, 0) AS load_ratio,
  CASE
    WHEN history_days < 28 OR chronic_load = 0 THEN NULL
    WHEN acute_load / NULLIF(chronic_load, 0) < 0.8 THEN 'low'
    WHEN acute_load / NULLIF(chronic_load, 0) <= 1.4 THEN 'optimal'
    ELSE 'high'
  END AS load_ratio_zone,
  focus_low_aerobic_28d,
  focus_high_aerobic_28d,
  focus_anaerobic_28d,
  last_activity_date,
  -- VO2 max is only recalculated on some days: carry the latest known value forward.
  (SELECT v.vo2max FROM vo2 v WHERE v.user_id = win.user_id AND v.d <= win.d
   ORDER BY v.d DESC LIMIT 1) AS vo2max,
  (SELECT v.vo2max FROM vo2 v WHERE v.user_id = win.user_id AND v.d <= win.d - 28
   ORDER BY v.d DESC LIMIT 1) AS vo2max_28d_ago
FROM win
"""


# ── migration ─────────────────────────────────────────────────────────────────
def migrate(url: str, s: str, sources: list[str]) -> None:
    """Brings the schema up to date for these sources (in priority order)."""
    t = ident(s)
    priority_sql(sources)                                  # validate before touching anything
    with connect(url) as conn, conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (_LOCK,))
        conn.execute(f"CREATE SCHEMA IF NOT EXISTS {t}")
        for table, spec in TABLES.items():
            conn.execute(table_ddl(s, table))
            for f in table_fields(table):                  # new columns come in nullable, like in BigQuery
                conn.execute(f"ALTER TABLE {t}.{ident(table)} ADD COLUMN IF NOT EXISTS {_column(f)}")
            if spec["key"]:
                cols = ", ".join(spec["key"])
                conn.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS {table}_key ON {t}.{ident(table)} ({cols}) "
                             "NULLS NOT DISTINCT")
            for i, cols in enumerate(spec["index"]):
                conn.execute(f"CREATE INDEX IF NOT EXISTS {table}_i{i} ON {t}.{ident(table)} ({', '.join(cols)})")
        for stmt in STATE_DDL.format(s=t).split(";"):
            if stmt.strip():
                conn.execute(stmt)
        for view in reversed(VIEWS):
            conn.execute(f"DROP VIEW IF EXISTS {t}.{view}")
        conn.execute(f"CREATE VIEW {t}.v_daily_health AS {daily_health_sql(s, sources)}")
        conn.execute(f"CREATE VIEW {t}.v_activities AS {activities_sql(s, sources)}")
        conn.execute(f"CREATE VIEW {t}.v_training_load_daily AS {training_load_sql(s)}")
