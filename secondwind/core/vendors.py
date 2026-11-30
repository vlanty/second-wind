"""Whose watch the data come from, for texts that name it ("our estimate, not Garmin's").

The names come from the source registry and the enabled sources (DATA_SOURCES, order =
priority), so no text names a vendor in the code. With no known watch the texts stay neutral."""

from __future__ import annotations

import os

from secondwind.core.registry import registry


def source_name(code: str | None) -> str | None:
    return (registry().sources.get(code or "") or {}).get("name")


def name() -> str | None:
    """"Garmin", "Garmin / Polar" for several watches, None if no enabled source is a watch."""
    codes = [c.strip() for c in os.environ.get("DATA_SOURCES", "").split(",") if c.strip()]
    names = [source_name(c) for c in codes if (registry().sources.get(c) or {}).get("watch")]
    return " / ".join(n for n in names if n) or None
