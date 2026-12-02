"""Postgres tables come from the same schema files as BigQuery; the bot's views have the same columns."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from secondwind.adapters.postgres import schema
from secondwind.core.registry import registry

ROOT = Path(__file__).resolve().parent.parent
TF_MODULE = ROOT / "terraform" / "modules" / "secondwind"
BQ_SQL = TF_MODULE / "sql"


def test_one_set_of_schema_files_for_both_warehouses():
    """BigQuery (Terraform) and Postgres read the same files, so a new column reaches both."""
    tf = (TF_MODULE / "main.tf").read_text()
    assert "schemas/${each.key}.json" in tf or "schemas_dir" in tf
    files = {p.stem for p in schema.SCHEMAS_DIR.glob("*.json")}
    assert files == set(schema.TABLES)
    assert not (TF_MODULE / "schemas").exists(), "schemas live in secondwind/contracts/schemas only"


@pytest.mark.parametrize("table", sorted(schema.TABLES))
def test_table_columns_follow_the_schema_file(table):
    fields = json.loads((schema.SCHEMAS_DIR / f"{table}.json").read_text())
    ddl = schema.table_ddl("s", table)
    for f in fields:
        pg = schema.PG_TYPES[f["type"]] + ("[]" if f.get("mode") == "REPEATED" else "")
        line = re.search(rf'^\s+"{f["name"]}" ([^,\n]+)', ddl, re.M)
        assert line, (table, f["name"])
        assert line.group(1).startswith(pg), (table, f["name"], line.group(1))
        assert ("NOT NULL" in line.group(1)) == (f.get("mode") == "REQUIRED"), (table, f["name"])


def test_types():
    assert schema.PG_TYPES == {"STRING": "text", "INT64": "bigint", "FLOAT64": "double precision",
                               "BOOL": "boolean", "DATE": "date", "TIMESTAMP": "timestamptz", "JSON": "jsonb"}


def _registry_columns():
    """Generated columns, in registry order: the same rule as the BigQuery templates (terraform locals)."""
    metrics = list(registry().metrics.values())
    daily = [m["daily_column"] for m in metrics if m.get("daily_column")]
    groups = list(dict.fromkeys(m["group"] for m in metrics if m.get("daily_column")))
    workout = [m["workout_column"] for m in metrics if m.get("workout_column")]
    return daily, groups, workout


def test_view_columns_match_bigquery(pg_url, pg_schema):
    import psycopg

    schema.migrate(pg_url, pg_schema, ["garmin"])
    daily, groups, workout = _registry_columns()
    expected = {
        "v_daily_health": ["user_id", "date", "sleep_start", "sleep_end", *daily,
                           *[c for g in groups for c in (f"{g}_source", f"{g}_method")], "sources"],
        "v_activities": ["user_id", "session_id", "activity_id", "source", "activity_date", "start_time", "name",
                         "type", "sport", "device_id", *workout, "hr_zone_calc", "hr_zone_bounds", "lthr",
                         "fit_max_hr", "fit_resting_hr", "zones_date", "also_in"],
        "v_training_load_daily": ["user_id", "date", "load_method", "daily_load", "activities", "acute_load",
                                  "chronic_load", "load_ratio", "load_ratio_zone", "focus_low_aerobic_28d",
                                  "focus_high_aerobic_28d", "focus_anaerobic_28d", "last_activity_date", "vo2max",
                                  "vo2max_28d_ago"],
    }
    with psycopg.connect(pg_url) as conn:
        for view, cols in expected.items():
            got = [r[0] for r in conn.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_schema = %s AND table_name = %s "
                "ORDER BY ordinal_position", (pg_schema, view))]
            assert got == cols, view


def test_bigquery_views_end_with_the_same_fixed_columns():
    """The hand-written parts of the BigQuery views name the columns listed above."""
    acts = (BQ_SQL / "v_activities.sql").read_text()
    for c in ("activity_id", "activity_date", "start_time", "hr_zone_calc", "hr_zone_bounds", "lthr", "fit_max_hr",
              "fit_resting_hr", "zones_date", "also_in"):
        assert f"AS {c}" in acts, c
    load = (BQ_SQL / "v_training_load_daily.sql").read_text()
    for c in ("load_method", "load_ratio", "load_ratio_zone", "last_activity_date", "vo2max_28d_ago"):
        assert f"AS {c}" in load, c


def test_migrate_is_repeatable_and_keeps_data(pg_url, pg_schema):
    import psycopg

    schema.migrate(pg_url, pg_schema, ["garmin"])
    with psycopg.connect(pg_url) as conn:
        conn.execute(f'INSERT INTO "{pg_schema}".ingest_state (user_id, source, last_status) '
                     "VALUES ('u-1', 'garmin', 'ok')")
    schema.migrate(pg_url, pg_schema, ["garmin", "amazfit"])     # sources changed: views rebuilt
    with psycopg.connect(pg_url) as conn:
        assert conn.execute(f'SELECT count(*) FROM "{pg_schema}".ingest_state').fetchone()[0] == 1


def test_migrate_adds_a_new_column_to_an_existing_table(pg_url, pg_schema, monkeypatch):
    import psycopg

    schema.migrate(pg_url, pg_schema, ["garmin"])
    original = schema.table_fields

    def with_extra(table):
        fields = original(table)
        return fields + [{"name": "new_col", "type": "STRING", "mode": "NULLABLE"}] if table == "devices" else fields

    monkeypatch.setattr(schema, "table_fields", with_extra)
    schema.migrate(pg_url, pg_schema, ["garmin"])
    with psycopg.connect(pg_url) as conn:
        cols = [r[0] for r in conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = %s AND table_name = 'devices'",
            (pg_schema,))]
    assert "new_col" in cols


def test_source_priority_is_validated():
    with pytest.raises(ValueError):
        schema.priority_sql(["garmin'; DROP TABLE x; --"])
    assert schema.priority_sql(["garmin", "amazfit"]) == (
        "CASE source WHEN 'garmin' THEN 0 WHEN 'amazfit' THEN 1 WHEN 'calculated' THEN 2 ELSE 999 END")


def test_migration_only_adds_it_never_drops(pg_url, pg_schema):
    """An older program must keep working on a newer database: nothing a newer version added is removed."""
    import psycopg

    schema.migrate(pg_url, pg_schema, ["garmin"])
    with psycopg.connect(pg_url, autocommit=True) as conn:
        conn.execute(f'ALTER TABLE "{pg_schema}".devices ADD COLUMN extra_from_the_future text')
        conn.execute(f'CREATE TABLE "{pg_schema}".table_from_the_future (x int)')
        conn.execute(f'INSERT INTO "{pg_schema}".table_from_the_future VALUES (1)')
    schema.migrate(pg_url, pg_schema, ["garmin"])
    with psycopg.connect(pg_url) as conn:
        cols = [r[0] for r in conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = %s AND table_name = 'devices'",
            (pg_schema,))]
        assert "extra_from_the_future" in cols
        assert conn.execute(f'SELECT count(*) FROM "{pg_schema}".table_from_the_future').fetchone()[0] == 1
