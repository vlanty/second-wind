"""Shared fixtures.

Postgres tests run against a real server: set SECONDWIND_TEST_DATABASE_URL, for example

    docker run -d --name sw-pg-test -e POSTGRES_PASSWORD=test -e POSTGRES_DB=sw -p 55432:5432 postgres:18
    export SECONDWIND_TEST_DATABASE_URL=postgresql://postgres:test@localhost:55432/sw

Without it they are skipped locally; in CI (CI=true) a missing server is an error, so they never
go silently unrun there.
"""

from __future__ import annotations

import os
import uuid

import pytest

PG_ENV = "SECONDWIND_TEST_DATABASE_URL"


@pytest.fixture
def pg_url() -> str:
    url = os.environ.get(PG_ENV, "").strip()
    if not url:
        if os.environ.get("CI"):
            pytest.fail(f"{PG_ENV} is not set: CI must run the Postgres tests")
        pytest.skip(f"{PG_ENV} is not set")
    return url


@pytest.fixture
def pg_schema(pg_url):
    """A fresh, empty schema per test; dropped afterwards."""
    import psycopg

    name = f"t_{uuid.uuid4().hex[:12]}"
    yield name
    with psycopg.connect(pg_url, autocommit=True) as conn:
        conn.execute(f'DROP SCHEMA IF EXISTS "{name}" CASCADE')
