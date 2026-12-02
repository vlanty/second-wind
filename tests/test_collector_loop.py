"""The collector container wakes up by itself (no Cloud Scheduler on a VPS). Written before the code."""

import pytest

from secondwind.apps.collector import loop


class Clock:
    """Fake time: `run` takes `duration` seconds, `sleep` advances time."""

    def __init__(self, duration=60.0):
        self.t, self.duration, self.starts, self.sleeps = 0.0, duration, [], []

    def now(self):
        return self.t

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.t += seconds

    def run(self):
        self.starts.append(self.t)
        self.t += self.duration
        return 0


def _go(clock, cycles, run=None, hours=4):
    left = [cycles]

    def stop():
        left[0] -= 1
        return left[0] <= 0

    return loop.run_forever(run or clock.run, interval_hours=hours, sleep=clock.sleep, now=clock.now, should_stop=stop)


def test_runs_at_once_then_every_interval_from_the_start_of_a_run():
    c = Clock(duration=600)
    assert _go(c, 3) == 3
    assert c.starts == [0, 4 * 3600, 8 * 3600]            # start to start: a long run does not push the next one
    assert c.sleeps == [4 * 3600 - 600, 4 * 3600 - 600]


def test_a_run_longer_than_the_interval_is_followed_at_once():
    c = Clock(duration=5 * 3600)
    _go(c, 2)
    assert c.starts == [0, 5 * 3600] and c.sleeps == []


def test_a_failed_or_crashing_run_does_not_stop_the_loop(caplog):
    c = Clock()
    results = iter([1, RuntimeError("boom"), 0])

    def run():
        r = next(results)
        c.starts.append(c.t)
        c.t += 1
        if isinstance(r, Exception):
            raise r
        return r

    assert _go(c, 3, run) == 3
    assert len(c.starts) == 3
    assert "boom" in caplog.text


def test_stop_request_ends_the_wait_between_runs():
    c = Clock()
    assert _go(c, 1) == 1 and c.sleeps == []              # asked to stop after the first run: no sleeping


@pytest.mark.parametrize("raw,expected", [(None, 4.0), ("", 4.0), ("1", 1.0), ("6", 6.0), ("24", 24.0), (" 12 ", 12.0)])
def test_interval_from_the_environment(raw, expected):
    assert loop.interval_hours({} if raw is None else {"SYNC_INTERVAL_HOURS": raw}) == expected


@pytest.mark.parametrize("raw", ["0", "25", "-1", "often", "1.5", "NaN"])
def test_a_bad_interval_is_refused_with_its_name(raw):
    with pytest.raises(ValueError, match="SYNC_INTERVAL_HOURS"):
        loop.interval_hours({"SYNC_INTERVAL_HOURS": raw})


def test_main_with_a_bad_interval_runs_nothing(monkeypatch):
    ran = []
    monkeypatch.setattr(loop.collector, "main", lambda: ran.append(1) or 0)
    monkeypatch.setenv("SYNC_INTERVAL_HOURS", "never")
    assert loop.main() == 2 and ran == []


def test_the_loop_leaves_a_heartbeat_for_the_container_health_check(tmp_path, monkeypatch):
    monkeypatch.setenv("HEARTBEAT_FILE", str(tmp_path / "beat"))
    import os
    import time
    c = Clock()
    _go(c, 1)
    beat = tmp_path / "beat"
    assert beat.exists()
    assert loop.is_alive(beat, max_age_hours=9) is True
    old = time.time() - 10 * 3600
    os.utime(beat, (old, old))
    assert loop.is_alive(beat, max_age_hours=9) is False         # no cycle for two intervals: the loop is stuck
    assert loop.is_alive(tmp_path / "missing", max_age_hours=9) is False
