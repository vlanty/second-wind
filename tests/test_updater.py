"""The night updater: a new version of the programs from the `stable` tag, a copy of the database
first, a check that the bot came up, and the previous version back if it did not. Written before the code."""

import json
from datetime import datetime, timedelta, timezone

import pytest

from secondwind.apps.updater import main as updater

REPO = "ghcr.io/vlanty/second-wind"
NOW = datetime(2026, 12, 2, 4, 5, tzinfo=timezone.utc)
OLD = {"bot": "sha256:" + "a" * 64, "collector": "sha256:" + "b" * 64, "backup": "sha256:" + "c" * 64}
NEW = {"bot": "sha256:" + "d" * 64, "collector": "sha256:" + "e" * 64, "backup": "sha256:" + "f" * 64}


class FakeDocker:
    """Everything the updater does to Docker, recorded in order."""

    def __init__(self, stable, running, healthy_after=(True,), backup_ok=True):
        self.stable, self.running = dict(stable), dict(running)
        self.healthy_after, self.backup_ok = list(healthy_after), backup_ok
        self.log = []

    def stable_digest(self, image):
        self.log.append(("stable_digest", image))
        return self.stable[image.rsplit("/", 1)[1].split(":")[0]]

    def running_digest(self, service):
        return self.running[service]

    def pull(self, ref):
        self.log.append(("pull", ref))

    def up(self, env):
        self.log.append(("up", dict(env)))
        self.running = {k: v.split("@")[1] for k, v in ((k.removesuffix("_IMAGE").lower(), v) for k, v in env.items())}

    def wait_healthy(self, service, timeout):
        self.log.append(("wait_healthy", service, timeout))
        return self.healthy_after.pop(0) if self.healthy_after else True

    def backup_now(self):
        self.log.append(("backup", None))
        if not self.backup_ok:
            raise updater.UpdateError("backup failed")

    @property
    def names(self):
        return [e[0] for e in self.log]


def make(tmp_path, docker, **kw):
    return updater.Updater(docker=docker, repo=REPO, state_dir=tmp_path, version_of=lambda d: kw.get("version", "v1.2.0"))


def notice(tmp_path):
    p = tmp_path / "notice.json"
    return json.loads(p.read_text()) if p.exists() else None


def test_nothing_new_changes_nothing(tmp_path):
    d = FakeDocker(stable=OLD, running=OLD)
    assert make(tmp_path, d).run(NOW) == "current"
    assert d.names == ["stable_digest"] * 3 and notice(tmp_path) is None


def test_a_new_version_is_backed_up_pulled_started_and_checked_in_that_order(tmp_path):
    d = FakeDocker(stable=NEW, running=OLD)
    assert make(tmp_path, d).run(NOW) == "updated"
    order = [n for n in d.names if n != "stable_digest"]
    assert order == ["backup", "pull", "pull", "pull", "up", "wait_healthy"]
    up = next(e for e in d.log if e[0] == "up")[1]
    assert up == {f"{k.upper()}_IMAGE": f"{REPO}/{k}@{v}" for k, v in NEW.items()}      # pinned by digest, not by tag
    assert notice(tmp_path) == {"kind": "updated", "version": "v1.2.0"}
    assert (tmp_path / "images.env").read_text().splitlines() == sorted(
        f"{k.upper()}_IMAGE={REPO}/{k}@{v}" for k, v in NEW.items())


def test_the_bot_is_waited_for_three_minutes(tmp_path):
    d = FakeDocker(stable=NEW, running=OLD)
    make(tmp_path, d).run(NOW)
    assert ("wait_healthy", "bot", 180) in d.log


def test_an_unhealthy_bot_brings_the_previous_version_back_and_says_so(tmp_path):
    d = FakeDocker(stable=NEW, running=OLD, healthy_after=(False, True))
    assert make(tmp_path, d, version="v1.3.0").run(NOW) == "rolled_back"
    ups = [e[1] for e in d.log if e[0] == "up"]
    assert len(ups) == 2
    assert ups[1] == {f"{k.upper()}_IMAGE": f"{REPO}/{k}@{v}" for k, v in OLD.items()}
    assert notice(tmp_path) == {"kind": "rolled_back", "version": "v1.3.0"}
    assert (tmp_path / "images.env").read_text().count(OLD["bot"]) == 1                # old versions are what is stored


def test_a_version_that_failed_is_not_tried_again_but_a_newer_one_is(tmp_path):
    d = FakeDocker(stable=NEW, running=OLD, healthy_after=(False, True))
    u = make(tmp_path, d)
    u.run(NOW)
    d.log.clear()
    d.running = dict(OLD)
    assert u.run(NOW + timedelta(days=1)) == "blocked" and "pull" not in d.names
    newer = {k: "sha256:" + "9" * 64 for k in NEW}
    d.stable = newer
    d.healthy_after = [True]
    assert u.run(NOW + timedelta(days=2)) == "updated"


def test_the_block_survives_a_restart_of_the_updater(tmp_path):
    d = FakeDocker(stable=NEW, running=OLD, healthy_after=(False, True))
    make(tmp_path, d).run(NOW)
    d2 = FakeDocker(stable=NEW, running=OLD)
    assert make(tmp_path, d2).run(NOW + timedelta(days=1)) == "blocked"


def test_a_failed_backup_stops_the_update_before_anything_is_pulled(tmp_path):
    d = FakeDocker(stable=NEW, running=OLD, backup_ok=False)
    assert make(tmp_path, d).run(NOW) == "skipped"
    assert "pull" not in d.names and "up" not in d.names
    assert notice(tmp_path) is None                         # tried again tomorrow, no message every night


def test_the_updater_replaces_neither_itself_nor_the_database(tmp_path):
    assert updater.SERVICES == ("bot", "collector", "backup")
    d = FakeDocker(stable=NEW, running=OLD)
    make(tmp_path, d).run(NOW)
    assert not any("updater" in str(e) or "postgres" in str(e) for e in d.log)


def test_a_version_that_was_installed_is_not_installed_again_when_the_digests_are_written_differently(tmp_path):
    """Whatever form Docker reports a running digest in, one successful update is not repeated every night."""
    d = FakeDocker(stable=NEW, running=OLD)
    u = make(tmp_path, d)
    assert u.run(NOW) == "updated"
    d.running = {k: "sha256:" + "0" * 64 for k in NEW}           # the running image is reported with other digests
    d.log.clear()
    assert u.run(NOW + timedelta(days=1)) == "current"
    assert "pull" not in d.names and "up" not in d.names and "backup" not in d.names


def test_a_first_run_compares_with_what_is_running(tmp_path):
    d = FakeDocker(stable=OLD, running=OLD)
    assert make(tmp_path, d).run(NOW) == "current"          # no state file yet: nothing to update, nothing recorded as failed


def test_a_corrupt_state_file_is_ignored(tmp_path):
    (tmp_path / "updater.json").write_text("{not json")
    d = FakeDocker(stable=NEW, running=OLD)
    assert make(tmp_path, d).run(NOW) == "updated"


# ── only our own images and containers ───────────────────────────────────────
@pytest.mark.parametrize("repo", ["docker.io/someone/else", "evil.example/second-wind", "ghcr.io/vlanty/second-wind/../x",
                                  "ghcr.io/vlanty/second-wind@sha256:abc", "", "ghcr.io/vlanty/second wind"])
def test_an_image_repository_outside_the_allowed_form_is_refused(tmp_path, repo):
    with pytest.raises(ValueError):
        updater.Updater(docker=FakeDocker(OLD, OLD), repo=repo, state_dir=tmp_path, version_of=lambda d: "v1")


def test_a_digest_that_is_not_a_digest_is_refused(tmp_path):
    bad = {**NEW, "bot": "sha256:abc; rm -rf /"}
    with pytest.raises(updater.UpdateError):
        make(tmp_path, FakeDocker(stable=bad, running=OLD)).run(NOW)


def test_versions_are_plain_names(tmp_path):
    for v in ("v1.2.0", "v10.0.3-rc1"):
        assert updater.valid_version(v)
    for v in ("", "1.2", "<b>v1</b>", "v1.2.0\n/start", "v1 2", "x" * 80):
        assert not updater.valid_version(v)


# ── the real Docker calls, as the command lines they build ───────────────────
class Runner:
    def __init__(self, outputs=None):
        self.calls, self.outputs = [], outputs or {}

    def __call__(self, argv, **kw):
        self.calls.append(list(argv))
        if "ps" in argv and "-q" in argv:
            return "abc123"                                  # the container id of a service
        for key, out in self.outputs.items():
            if key in " ".join(argv):
                return out
        return ""


def cli(runner=None):
    return updater.DockerCli(runner or Runner(), project="second-wind", compose_file="/deploy/compose.yml",
                             env_file="/state/images.env", sleep=lambda s: None, now=iter(range(0, 10_000, 5)).__next__)


def test_only_commands_on_our_project_and_our_images_are_ever_issued():
    r = Runner({"inspect --format": "sha256:" + "a" * 64})
    c = cli(r)
    c.stable_digest(f"{REPO}/bot:stable")
    c.pull(f"{REPO}/bot@{NEW['bot']}")
    c.up({"BOT_IMAGE": f"{REPO}/bot@{NEW['bot']}"})
    c.backup_now()
    for argv in r.calls:
        assert argv[0] == "docker"
        if argv[1] == "compose":
            assert argv[2:4] == ["-p", "second-wind"]
        else:
            assert argv[1] in ("pull", "buildx", "inspect")
        text = " ".join(argv)
        for forbidden in ("rm", "prune", "volume", "--privileged", "system", "kill", "down", "-v"):
            assert forbidden not in argv, text


def test_up_only_touches_the_updatable_services():
    r = Runner()
    cli(r).up({"BOT_IMAGE": "x"})
    up = next(a for a in r.calls if "up" in a)
    assert up[-3:] == ["bot", "collector", "backup"] and "--no-deps" in up and "-d" in up


def test_the_backup_is_run_through_the_backup_service():
    r = Runner()
    cli(r).backup_now()
    assert r.calls[0][:4] == ["docker", "compose", "-p", "second-wind"]
    assert "run" in r.calls[0] and "--rm" in r.calls[0] and "backup" in r.calls[0] and "once" in r.calls[0]


def test_health_is_the_containers_own_health_status_with_a_timeout():
    ok = Runner({"inspect": "healthy"})
    assert cli(ok).wait_healthy("bot", 30) is True
    bad = Runner({"inspect": "unhealthy"})
    assert cli(bad).wait_healthy("bot", 30) is False
    starting = Runner({"inspect": "starting"})
    assert cli(starting).wait_healthy("bot", 30) is False           # still not healthy when the time is up


# ── when it runs ─────────────────────────────────────────────────────────────
def test_due_once_a_day_after_the_update_hour(tmp_path):
    u = make(tmp_path, FakeDocker(OLD, OLD))
    assert u.due(datetime(2026, 12, 2, 3, 59, tzinfo=timezone.utc), hour=4) is False
    assert u.due(datetime(2026, 12, 2, 4, 0, tzinfo=timezone.utc), hour=4) is True
    u.run(NOW)
    assert u.due(datetime(2026, 12, 2, 18, tzinfo=timezone.utc), hour=4) is False
    assert u.due(datetime(2026, 12, 3, 4, 1, tzinfo=timezone.utc), hour=4) is True


def test_updates_can_be_switched_off(tmp_path, monkeypatch):
    assert updater.enabled({}) is True
    assert updater.enabled({"AUTO_UPDATE": "off"}) is False
    assert updater.enabled({"AUTO_UPDATE": "on"}) is True
    with pytest.raises(ValueError, match="AUTO_UPDATE"):
        updater.enabled({"AUTO_UPDATE": "sometimes"})


def test_the_version_is_read_from_the_stable_tags_annotation():
    sample = json.dumps({"manifest": {"annotations": {"org.opencontainers.image.version": "v1.2.0"}}})
    assert cli(Runner({"imagetools inspect": sample})).stable_version(f"{REPO}/bot:stable") == "v1.2.0"
    assert cli(Runner({"imagetools inspect": "{}"})).stable_version(f"{REPO}/bot:stable") == ""
    hostile = json.dumps({"manifest": {"annotations": {"org.opencontainers.image.version": "<b>v1</b>"}}})
    assert cli(Runner({"imagetools inspect": hostile})).stable_version(f"{REPO}/bot:stable") == ""
