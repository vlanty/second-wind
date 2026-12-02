"""Nightly copies of the database (a VPS install), kept on the server's disk.

Env:
  DATABASE_URL    the database (its password goes to pg_dump through PGPASSWORD, never a command line)
  DB_SCHEMA       the schema to copy (default secondwind)
  BACKUP_DIR      where the copies go (default /backups); private to the owner of the folder
  BACKUP_HOUR     hour (UTC, 0-23) after which the day's copy is made (default 3)

  python -m secondwind.apps.backup.main        keeps running: one copy a day
  python -m secondwind.apps.backup.main once   makes the copies now (the updater does this before an update)
"""

from __future__ import annotations

import gzip
import logging
import os
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urlsplit

from secondwind.adapters.backups import KINDS, copies, latest_light, name_for, prune  # noqa: F401  (latest_light: re-exported)

logger = logging.getLogger("backup")

DEFAULT_HOUR = 3
RETRY_SECONDS = 1800
CHECK_SECONDS = 300


class BackupError(RuntimeError):
    pass


def backup_hour(env: Mapping[str, str]) -> int:
    raw = (env.get("BACKUP_HOUR") or "").strip()
    if not raw:
        return DEFAULT_HOUR
    if not raw.isdigit() or not 0 <= int(raw) <= 23:
        raise ValueError("BACKUP_HOUR must be a whole hour from 0 to 23")
    return int(raw)


def _pg_env(url: str) -> dict[str, str]:
    parts = urlsplit(url)
    if not parts.hostname or not parts.path.strip("/"):
        raise BackupError("DATABASE_URL is not a database address")
    env = {"PGHOST": parts.hostname, "PGPORT": str(parts.port or 5432), "PGDATABASE": parts.path.strip("/")}
    if parts.username:
        env["PGUSER"] = unquote(parts.username)
    if parts.password:
        env["PGPASSWORD"] = unquote(parts.password)
    return env


def _folder(env: Mapping[str, str]) -> Path:
    folder = Path(env.get("BACKUP_DIR") or "/backups")
    folder.mkdir(parents=True, exist_ok=True)
    os.chmod(folder, 0o700)                      # health data: the owner of the folder only
    return folder


def run_once(env: Mapping[str, str], dump: Callable, now: datetime) -> list[Path]:
    """Makes today's `full` and `light` copies; an old copy is replaced only by a complete new one."""
    folder, pg_env = _folder(env), _pg_env(env.get("DATABASE_URL", ""))
    schema = (env.get("DB_SCHEMA") or "secondwind").strip()
    day = now.astimezone(timezone.utc).date().isoformat()
    made = []
    for kind in KINDS:
        argv = ["pg_dump", "--no-owner", "--no-privileges", f"--schema={schema}"]
        if kind == "light":
            argv.append(f"--exclude-table-data={schema}.streams")      # rebuilt from the watch's files
        final = folder / name_for(kind, day)
        part = folder / f".{final.name}.part"
        try:
            fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb") as out:
                code = dump(argv, pg_env, out)
            if code != 0:
                raise BackupError(f"pg_dump ended with code {code}")
            os.replace(part, final)
        except BaseException:
            part.unlink(missing_ok=True)
            raise
        made.append(final)
    for old in prune(folder):
        logger.info("removed the old copy %s", old.name)
    logger.info("copies made: %s", ", ".join(p.name for p in made))
    return made


def due(folder: Path, now: datetime, hour: int) -> bool:
    """After the backup hour, when today's copies are not there yet (also after a night the server was off)."""
    now = now.astimezone(timezone.utc)
    if now.hour < hour:
        return False
    day = now.date().isoformat()
    return not all((Path(folder) / name_for(kind, day)).exists() for kind in KINDS)


def pg_dump(argv: list[str], env: Mapping[str, str], out) -> int:
    """The real thing: pg_dump's output streamed into `out`; its messages go to the container log."""
    proc = subprocess.Popen(argv, env={**os.environ, **env}, stdout=subprocess.PIPE)
    assert proc.stdout is not None
    shutil.copyfileobj(proc.stdout, out)
    return proc.wait()


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    env = dict(os.environ)
    try:
        hour = backup_hour(env)
        if (argv if argv is not None else sys.argv[1:]) == ["once"]:
            run_once(env, pg_dump, datetime.now(timezone.utc))
            return 0
    except (ValueError, BackupError) as e:
        logger.error("%s", e)
        return 1
    folder = _folder(env)
    logger.info("copies every day after %02d:00 UTC into %s", hour, folder)
    while True:
        wait = CHECK_SECONDS
        now = datetime.now(timezone.utc)
        if due(folder, now, hour):
            try:
                run_once(env, pg_dump, now)
            except Exception as e:  # noqa: BLE001 - tried again in half an hour; the old copies are intact
                logger.error("the copy failed (%s); trying again later", e)
                wait = RETRY_SECONDS
        time.sleep(wait)


if __name__ == "__main__":
    sys.exit(main())
