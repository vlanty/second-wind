"""The collector as a long-running container (a VPS has no Cloud Scheduler): run, wait, run again.

Env:
  SYNC_INTERVAL_HOURS   whole hours between the starts of two runs, 1-24 (default 4)
  HEARTBEAT_FILE        touched after every run; `is_alive` is the container's health check
Everything else is the collector's own (see main.py).

A run that fails or crashes is logged and the loop goes on: the bot reports a source that keeps
failing (core/alerts.py). SIGTERM ends the loop after the current run.
"""

from __future__ import annotations

import logging
import os
import signal
import sys
import time
from collections.abc import Callable, Mapping
from pathlib import Path

from secondwind.apps.collector import main as collector

logger = logging.getLogger("collector")

DEFAULT_HOURS = 4
DEFAULT_HEARTBEAT = "/tmp/collector-heartbeat"


def interval_hours(env: Mapping[str, str]) -> float:
    raw = (env.get("SYNC_INTERVAL_HOURS") or "").strip()
    if not raw:
        return float(DEFAULT_HOURS)
    if not raw.isdigit() or not 1 <= int(raw) <= 24:
        raise ValueError("SYNC_INTERVAL_HOURS must be a whole number of hours from 1 to 24")
    return float(raw)


def run_forever(run: Callable[[], int], *, interval_hours: float, sleep: Callable[[float], None],
                now: Callable[[], float], should_stop: Callable[[], bool],
                heartbeat: Path | None = None) -> int:
    """Runs at once, then every `interval_hours` counted from the start of the previous run.
    Returns how many runs were made."""
    if heartbeat is None and os.environ.get("HEARTBEAT_FILE"):
        heartbeat = Path(os.environ["HEARTBEAT_FILE"])

    def beat() -> None:
        if heartbeat is not None:
            try:
                heartbeat.touch()
            except OSError as e:
                logger.warning("could not write the heartbeat: %s", e)

    cycles = 0
    while True:
        started = now()
        beat()                      # alive and starting a run; a run stuck for long stops this and the check fails
        try:
            code = run()
            if code:
                logger.error("the run ended with code %s; the next one is at the usual time", code)
        except Exception:  # noqa: BLE001 - whatever went wrong, the next cycle gets its chance
            logger.exception("the run crashed; the next one is at the usual time")
        cycles += 1
        beat()
        if should_stop():
            return cycles
        wait = interval_hours * 3600 - (now() - started)
        if wait > 0:
            sleep(wait)


def is_alive(heartbeat: Path | str, max_age_hours: float) -> bool:
    """False when no run has finished for `max_age_hours`: the loop is stuck or the container is new and broken."""
    try:
        age = time.time() - Path(heartbeat).stat().st_mtime
    except OSError:
        return False
    return age <= max_age_hours * 3600


def main() -> int:
    env = dict(os.environ)
    try:
        hours = interval_hours(env)
    except ValueError as e:
        logger.error("%s", e)
        return 2
    stop = False

    def request_stop(signum, frame):
        nonlocal stop
        stop = True

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    def sleep(seconds: float) -> None:
        end = time.monotonic() + seconds
        while not stop and time.monotonic() < end:
            time.sleep(min(5.0, max(0.0, end - time.monotonic())))

    logger.info("collector loop: every %g hours", hours)
    run_forever(collector.main, interval_hours=hours, sleep=sleep, now=time.monotonic,
                should_stop=lambda: stop, heartbeat=Path(env.get("HEARTBEAT_FILE") or DEFAULT_HEARTBEAT))
    return 0


def _check() -> int:
    """`python -m secondwind.apps.collector.loop check`: the container health check (exit 0 = alive)."""
    hours = interval_hours(os.environ)
    return 0 if is_alive(os.environ.get("HEARTBEAT_FILE") or DEFAULT_HEARTBEAT, hours * 2 + 1) else 1


if __name__ == "__main__":
    sys.exit(_check() if sys.argv[1:] == ["check"] else main())
