"""The night updater of a VPS install: moves bot, collector and backup to the version the `stable`
tag points at, and back if the bot does not come up.

For a new version it: makes a copy of the database; pulls the three images (by digest, from the one
repository this install was set up with); starts them; waits up to three minutes for the bot's health
check. If the bot is healthy it leaves a note for the bot to pass on ("updated to v1.2.0"); if not, it
starts the previous images again, remembers that this version failed (it is not tried again; a newer
one is) and leaves the note "rolled back". The database is never restored: migrations only add
(adapters/postgres/schema.py), so the previous version runs on the migrated database.

It does not replace itself or the database, touches only containers of the `second-wind` compose
project, and runs only commands built in DockerCli.

Its own files (the images it pinned, the versions that failed) are in UPDATER_DIR, a volume no other
program mounts; the notes for the bot go to STATE_DIR, which the bot mounts read-only. It runs as root next
to Docker's socket, so nothing another program can write may steer it, and its writes never follow a link.

Env:
  UPDATER_DIR    its own files (default /updater)
  STATE_DIR      the notes for the bot (default /state)
  IMAGE_REPO     ghcr.io/<owner>/<repo>: where the images come from (default ghcr.io/vlanty/second-wind)
  UPDATE_HOUR    hour (UTC, 0-23) after which the night's check is made (default 4)
  AUTO_UPDATE    on (default) or off
"""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import sys
import time
import uuid
from collections.abc import Callable, Mapping
from datetime import datetime, timezone
from pathlib import Path

from secondwind.core.versions import valid_version

logger = logging.getLogger("updater")

SERVICES = ("bot", "collector", "backup")          # the updater is changed by `second-wind update`, the database never
PROJECT = "second-wind"
HEALTH_SECONDS = 180
DEFAULT_REPO = "ghcr.io/vlanty/second-wind"
DEFAULT_HOUR = 4
CHECK_SECONDS = 600
VERSION_ANNOTATION = "org.opencontainers.image.version"

_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_REPO = re.compile(r"^ghcr\.io/[a-z0-9][a-z0-9._-]*/[a-z0-9][a-z0-9._-]*$")


class UpdateError(RuntimeError):
    pass


def enabled(env: Mapping[str, str]) -> bool:
    raw = (env.get("AUTO_UPDATE") or "on").strip().lower()
    if raw not in ("on", "off"):
        raise ValueError("AUTO_UPDATE must be on or off")
    return raw == "on"


def update_hour(env: Mapping[str, str]) -> int:
    raw = (env.get("UPDATE_HOUR") or "").strip()
    if not raw:
        return DEFAULT_HOUR
    if not raw.isdigit() or not 0 <= int(raw) <= 23:
        raise ValueError("UPDATE_HOUR must be a whole hour from 0 to 23")
    return int(raw)


# ── Docker, as command lines ─────────────────────────────────────────────────
def _run(argv: list[str], **kw) -> str:
    try:
        done = subprocess.run(argv, check=True, capture_output=True, text=True, timeout=1800, **kw)
    except subprocess.CalledProcessError as e:
        raise UpdateError(f"{' '.join(argv[:4])} failed: {(e.stderr or '').strip()[-300:]}") from None
    except subprocess.TimeoutExpired:
        raise UpdateError(f"{' '.join(argv[:4])} took too long") from None
    return done.stdout.strip()


class DockerCli:
    """The only place that builds Docker commands. Everything goes through `docker compose -p <project>`,
    `docker pull <our image>` or read-only `inspect`s: nothing is removed, pruned or run with extra rights."""

    def __init__(self, runner: Callable = _run, *, project: str = PROJECT, compose_file: str, env_file: str,
                 base_env_file: str | None = None, sleep: Callable[[float], None] = time.sleep,
                 now: Callable[[], float] = time.monotonic) -> None:
        self.run, self.project, self.compose_file = runner, project, compose_file
        self.env_files = [f for f in (base_env_file, env_file) if f]
        self.sleep, self.now = sleep, now

    def _compose(self, *args: str) -> list[str]:
        argv = ["docker", "compose", "-p", self.project, "-f", self.compose_file]
        for f in self.env_files:
            argv += ["--env-file", f]
        return argv + list(args)

    def stable_digest(self, image: str) -> str:
        return self.run(["docker", "buildx", "imagetools", "inspect", "--format", "{{.Manifest.Digest}}", image])

    def stable_version(self, image: str) -> str:
        """The version name the release put on the tag, or "" when there is none (or it is not a plain name)."""
        out = self.run(["docker", "buildx", "imagetools", "inspect", "--format", "{{json .}}", image])
        try:
            version = json.loads(out)["manifest"]["annotations"][VERSION_ANNOTATION]
        except (ValueError, KeyError, TypeError):
            return ""
        return version if valid_version(version) else ""

    def pull(self, ref: str) -> None:
        self.run(["docker", "pull", ref])

    def up(self, env: Mapping[str, str]) -> None:
        self.run(self._compose("up", "-d", "--no-deps", "--pull", "never", *SERVICES), env={**os.environ, **env})

    def backup_now(self) -> None:
        self.run(self._compose("run", "--rm", "--no-deps", "backup", "python", "-m",
                               "secondwind.apps.backup.main", "once"))

    def _container(self, service: str) -> str:
        lines = self.run(self._compose("ps", "-q", service)).splitlines()
        return lines[0] if lines else ""

    def running_digest(self, service: str) -> str:
        """The repository digest of the image a service runs now."""
        container = self._container(service)
        if not container:
            raise UpdateError(f"{service} is not running")
        image_id = self.run(["docker", "inspect", "--format", "{{.Image}}", container])
        digests = json.loads(self.run(["docker", "image", "inspect", "--format", "{{json .RepoDigests}}", image_id]))
        for ref in digests or []:
            if "@" in ref:
                return ref.split("@", 1)[1]
        raise UpdateError(f"{service}: the running image has no repository digest")

    def wait_healthy(self, service: str, timeout: float) -> bool:
        start = self.now()
        while True:
            container = self._container(service)
            if container:
                status = self.run(["docker", "inspect", "--format", "{{.State.Health.Status}}", container])
                if status == "healthy":
                    return True
                if status == "unhealthy":
                    return False
            if self.now() - start >= timeout:
                return False
            self.sleep(5)


# ── the update ───────────────────────────────────────────────────────────────
OWN_FILES = ("updater.json", "images.env")


def write_file(path: Path, text: str, mode: int) -> None:
    """Whole or not at all, and never through a link left in place of the file or of its temporary copy."""
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.unlink(missing_ok=True)                     # removes a link itself, never what it points to
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), mode)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def private_dir(path: Path) -> Path:
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    os.chmod(path, 0o700)
    return path


def adopt_old_files(shared: Path, private: Path) -> None:
    """An older updater kept its files in the shared folder, where the bot could write. They move to the
    private folder once, unless it has its own already, and leave the shared one. A link is not followed."""
    private = private_dir(private)
    for name in OWN_FILES:
        old = Path(shared) / name
        if not old.exists() and not old.is_symlink():
            continue
        if not old.is_symlink() and not (private / name).exists():
            try:
                fd = os.open(old, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
                with os.fdopen(fd, encoding="utf-8") as f:
                    write_file(private / name, f.read(), 0o600)
            except (OSError, UnicodeDecodeError) as e:
                logger.warning("could not take over the old %s: %s", name, type(e).__name__)
        old.unlink(missing_ok=True)


class Updater:
    def __init__(self, *, docker, repo: str, state_dir: Path, version_of: Callable[[str], str],
                 notice_dir: Path | None = None) -> None:
        if not _REPO.fullmatch(repo):
            raise ValueError("IMAGE_REPO must look like ghcr.io/<owner>/<name>")
        self.docker, self.repo, self.version_of = docker, repo, version_of
        self.dir = private_dir(state_dir)
        self.notes = Path(notice_dir or state_dir)
        self.state_file, self.env_file, self.notice_file = (self.dir / "updater.json", self.dir / "images.env",
                                                            self.notes / "notice.json")

    # state: what failed, when it last ran
    def _state(self) -> dict:
        try:
            state = json.loads(self.state_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"blocked": []}
        return state if isinstance(state, dict) and isinstance(state.get("blocked"), list) else {"blocked": []}

    def _save(self, state: dict) -> None:
        write_file(self.state_file, json.dumps(state), 0o600)

    def _notice(self, kind: str, version: str) -> None:
        if not valid_version(version):
            logger.warning("no version name on the release: the owner is not told about this update")
            return
        # The bot reads it (read-only) and remembers the id of the last note it passed on.
        self.notes.mkdir(parents=True, exist_ok=True)
        os.chmod(self.notes, 0o755)
        note = {"kind": kind, "version": version, "id": uuid.uuid4().hex}
        write_file(self.notice_file, json.dumps(note), 0o644)

    def _write_env(self, env: Mapping[str, str]) -> None:
        write_file(self.env_file, "".join(f"{k}={v}\n" for k, v in sorted(env.items())), 0o600)

    def _images(self, digests: Mapping[str, str]) -> dict[str, str]:
        return {f"{s.upper()}_IMAGE": f"{self.repo}/{s}@{digests[s]}" for s in SERVICES}

    def due(self, now: datetime, hour: int) -> bool:
        now = now.astimezone(timezone.utc)
        return now.hour >= hour and self._state().get("last_run") != now.date().isoformat()

    def run(self, now: datetime) -> str:
        """One check. Returns: current | blocked | skipped | updated | rolled_back."""
        state = self._state()
        state["last_run"] = now.astimezone(timezone.utc).date().isoformat()
        try:
            return self._run(state)
        finally:
            self._save(state)

    def _run(self, state: dict) -> str:
        stable = {s: self.docker.stable_digest(f"{self.repo}/{s}:stable") for s in SERVICES}
        for service, digest in stable.items():
            if not _DIGEST.fullmatch(digest):
                raise UpdateError(f"{service}: the registry answered with something that is not a digest")
        running = {s: self.docker.running_digest(s) for s in SERVICES}
        if stable == running:
            return "current"
        release = "|".join(stable[s] for s in SERVICES)
        if release == state.get("installed"):
            return "current"       # installed by this updater; Docker may write a running digest in another form
        if release in state["blocked"]:
            logger.info("this version did not start before; waiting for a newer one")
            return "blocked"
        version = self.version_of(stable["bot"])
        logger.info("updating to %s", version or release[:19])
        try:
            self.docker.backup_now()
        except UpdateError as e:
            logger.error("no copy of the database could be made, so no update tonight: %s", e)
            return "skipped"
        for service, digest in stable.items():
            self.docker.pull(f"{self.repo}/{service}@{digest}")
        previous = self._images(running)
        self._write_env(self._images(stable))
        self.docker.up(self._images(stable))
        if self.docker.wait_healthy("bot", HEALTH_SECONDS):
            state["installed"] = release
            self._notice("updated", version)
            logger.info("updated")
            return "updated"
        logger.error("the bot did not become healthy: bringing the previous version back")
        state["blocked"] = [*state["blocked"], release][-20:]
        self._write_env(previous)
        self.docker.up(previous)
        if not self.docker.wait_healthy("bot", HEALTH_SECONDS):
            logger.error("the previous version is not healthy either: look at the logs of the bot")
        self._notice("rolled_back", version)
        return "rolled_back"


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    env = os.environ
    try:
        if not enabled(env):
            logger.info("AUTO_UPDATE is off: nothing to do")
            time.sleep(10 ** 9)
        hour = update_hour(env)
        notice_dir = Path(env.get("STATE_DIR") or "/state")
        own_dir = Path(env.get("UPDATER_DIR") or "/updater")
        notice_dir.mkdir(parents=True, exist_ok=True)
        os.chmod(notice_dir, 0o755)                     # the bot reads the notes; only the updater writes
        adopt_old_files(notice_dir, own_dir)
        docker = DockerCli(compose_file=env.get("COMPOSE_FILE") or "/deploy/compose.yml",
                           env_file=str(own_dir / "images.env"), base_env_file=env.get("BASE_ENV_FILE") or "/deploy/.env")
        repo = env.get("IMAGE_REPO") or DEFAULT_REPO
        updater = Updater(docker=docker, repo=repo, state_dir=own_dir, notice_dir=notice_dir,
                          version_of=lambda digest: docker.stable_version(f"{repo}/bot:stable"))
    except ValueError as e:
        logger.error("%s", e)
        return 2
    logger.info("checking for a new version every night after %02d:00 UTC", hour)
    while True:
        now = datetime.now(timezone.utc)
        if updater.due(now, hour):
            try:
                logger.info("result: %s", updater.run(now))
            except Exception as e:  # noqa: BLE001 - tried again tomorrow; nothing was changed before the failure
                logger.error("the update check failed: %s", e)
        time.sleep(CHECK_SECONDS)


if __name__ == "__main__":
    sys.exit(main())
