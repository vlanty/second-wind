"""Helpers shared by the warehouse writers (BigQuery, Postgres)."""

from __future__ import annotations


def dedupe(rows: list[dict], key: tuple[str, ...]) -> list[dict]:
    """Last row wins per key: an upsert fails if two incoming rows hit one stored row."""
    out: dict[tuple, dict] = {}
    for r in rows:
        out[tuple(r.get(k) for k in key)] = r
    return list(out.values())
