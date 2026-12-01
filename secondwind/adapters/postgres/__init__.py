"""Adapters on one Postgres database (the VPS install): data model, bot views, bot state.

Everything lives in one schema (`secondwind` by default). Tables come from the same schema files
as BigQuery (secondwind/contracts/schemas); `schema.migrate` creates and updates them.
"""

from __future__ import annotations

import re

import psycopg
from psycopg.rows import DictRow, dict_row

_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def ident(name: str) -> str:
    """A quoted schema / table name; only plain lowercase names are accepted."""
    if not _NAME.match(name):
        raise ValueError(f"not a valid name: {name!r}")
    return f'"{name}"'


def connect(url: str) -> psycopg.Connection[DictRow]:
    """A connection that returns rows as dicts and works in UTC, like BigQuery."""
    return psycopg.connect(url, row_factory=dict_row, options="-c timezone=UTC")
