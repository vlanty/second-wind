"""Copies of the database on the server's disk: one `full` and one `light` per day, the last KEEP of each.

`light` leaves out the big table that is rebuilt from the watch's files (streams); it is the one
the bot can send in Telegram. File names are `<kind>-YYYY-MM-DD.sql.gz`; nothing else in the folder
is ever touched.
"""

from __future__ import annotations

import re
from pathlib import Path

KEEP = 7
KINDS = ("full", "light")
_NAME = re.compile(r"^(full|light)-(\d{4}-\d{2}-\d{2})\.sql\.gz$")


def name_for(kind: str, day: str) -> str:
    return f"{kind}-{day}.sql.gz"


def copies(folder: Path, kind: str) -> list[Path]:
    """The folder's copies of one kind, newest first (by the date in the name)."""
    try:
        found = [(m.group(2), p) for p in Path(folder).iterdir()
                 if p.is_file() and (m := _NAME.match(p.name)) and m.group(1) == kind]
    except OSError:
        return []
    return [p for _, p in sorted(found, key=lambda x: x[0], reverse=True)]


def latest_light(folder: Path) -> Path | None:
    found = copies(folder, "light")
    return found[0] if found else None


def prune(folder: Path, keep: int = KEEP) -> list[Path]:
    """Deletes all but the newest `keep` of each kind; returns what was deleted."""
    removed = []
    for kind in KINDS:
        for old in copies(folder, kind)[keep:]:
            old.unlink(missing_ok=True)
            removed.append(old)
    return removed
