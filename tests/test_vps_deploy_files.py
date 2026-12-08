"""The files that start Second Wind on a server: compose.yml, the images, the release of versions.
Written before the code."""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
COMPOSE_PATH = ROOT / "deploy" / "vps" / "compose.yml"
ENV_EXAMPLE = ROOT / "deploy" / "vps" / ".env.example"
WORKFLOW = yaml.safe_load((ROOT / ".github" / "workflows" / "tests.yml").read_text())
COMPOSE = yaml.safe_load(COMPOSE_PATH.read_text())
SERVICES = COMPOSE["services"]
APP = ("bot", "collector", "backup")
IMAGES = ("bot", "collector", "backup", "updater", "installer")


def test_services():
    assert COMPOSE["name"] == "second-wind"
    assert set(SERVICES) == {"db", "bot", "collector", "backup", "updater"}


def test_nothing_is_published_to_the_network():
    for name, svc in SERVICES.items():
        assert "ports" not in svc, name
        assert "network_mode" not in svc and "privileged" not in svc and "pid" not in svc, name


def test_everything_restarts_by_itself():
    for name, svc in SERVICES.items():
        assert svc["restart"] == "unless-stopped", name


def test_database():
    db = SERVICES["db"]
    assert re.fullmatch(r"postgres:\d+\.\d+", db["image"])
    assert "healthcheck" in db and any("db" in str(v) for v in db["volumes"])
    assert "${POSTGRES_PASSWORD:?" in db["environment"]["POSTGRES_PASSWORD"]      # the install must set it


@pytest.mark.parametrize("name", ["bot", "collector", "backup"])
def test_programs_wait_for_a_healthy_database(name):
    svc = SERVICES[name]
    assert svc["depends_on"]["db"]["condition"] == "service_healthy"
    assert "@db:5432/" in svc["environment"]["DATABASE_URL"] and "${POSTGRES_PASSWORD" in svc["environment"]["DATABASE_URL"]


@pytest.mark.parametrize("name", ["bot", "collector"])
def test_the_programs_that_need_keys_read_them_from_env(name):
    svc = SERVICES[name]
    assert ".env" in str(svc["env_file"]) and svc["environment"]["PLATFORM"] == "vps"


def test_the_backup_service_gets_no_keys_but_the_database():
    assert "env_file" not in SERVICES["backup"] and "TELEGRAM" not in str(SERVICES["backup"])


def test_the_bot_polls_and_is_checked_by_its_health_address():
    bot = SERVICES["bot"]
    assert bot["environment"]["BOT_MODE"] == "polling"
    assert "/health" in str(bot["healthcheck"]["test"])
    mounts = [str(v) for v in bot["volumes"]]
    assert any(m.endswith(":ro") and "backups" in m for m in mounts)           # sends copies, never changes them
    assert any(":/state" in m and not m.endswith(":ro") for m in mounts)       # passes on the updater's notes


def test_the_collector_runs_its_own_schedule_and_is_checked_by_a_heartbeat():
    c = SERVICES["collector"]
    assert "secondwind.apps.collector.loop" in str(c["command"])
    assert "HEARTBEAT" in str(c["environment"]) and "loop" in str(c["healthcheck"]["test"]) \
        and "check" in str(c["healthcheck"]["test"])
    assert any(":/data" in str(v) and not str(v).endswith(":ro") for v in c["volumes"])


def test_the_backup_service_keeps_its_loop_and_can_run_once():
    b = SERVICES["backup"]
    assert "secondwind.apps.backup.main" in str(b["command"])
    assert any(":/backups" in str(v) and not str(v).endswith(":ro") for v in b["volumes"])


def test_only_the_updater_may_touch_docker():
    users = [n for n, s in SERVICES.items() if any("docker.sock" in str(v) for v in s.get("volumes", []))]
    assert users == ["updater"]
    updater = SERVICES["updater"]
    assert not any("docker.sock" in str(s.get("environment", "")) for n, s in SERVICES.items() if n != "updater")
    assert any(":/state" in str(v) for v in updater["volumes"]) and any("compose.yml" in str(v) for v in updater["volumes"])
    # No key is in its environment. It does read `.env`, read-only: starting a container means passing it its
    # settings. (Docker's socket is root on the server anyway: the point is that only this image has it.)
    assert "TELEGRAM_BOT_TOKEN" not in str(updater) and "env_file" not in updater
    assert any(str(v).endswith("/deploy/.env:ro") for v in updater["volumes"])


@pytest.mark.parametrize("name", APP)
def test_programs_run_with_no_extra_rights(name):
    svc = SERVICES[name]
    assert "no-new-privileges:true" in svc["security_opt"]
    assert svc["cap_drop"] == ["ALL"] and "cap_add" not in svc
    assert "user" not in svc or svc["user"] not in ("0", "root", 0)


@pytest.mark.parametrize("name,image", [("bot", "bot"), ("collector", "collector"), ("backup", "backup"),
                                        ("updater", "updater")])
def test_images_come_from_the_stable_tag_unless_an_exact_one_is_set(name, image):
    ref = SERVICES[name]["image"]
    var = f"{name.upper()}_IMAGE"
    assert ref == f"${{{var}:-ghcr.io/vlanty/second-wind/{image}:stable}}"


def test_the_updater_is_not_one_of_the_services_it_replaces():
    from secondwind.apps.updater import main as updater
    assert set(updater.SERVICES) == {"bot", "collector", "backup"} <= set(SERVICES)


def test_every_variable_compose_needs_is_in_the_example_file():
    text = COMPOSE_PATH.read_text()
    needed = set(re.findall(r"\$\{([A-Z_]+):\?", text))
    declared = {line.split("=")[0] for line in ENV_EXAMPLE.read_text().splitlines()
                if "=" in line and not line.startswith("#")}
    assert needed <= declared and {"TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "OWNER_USER_ID", "POSTGRES_PASSWORD",
                                   "DATA_SOURCES", "GARMIN_PERSONAL_API_KEY"} <= declared


def test_the_example_file_holds_no_secrets():
    for line in ENV_EXAMPLE.read_text().splitlines():
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            if any(w in key for w in ("TOKEN", "KEY", "PASSWORD", "SECRET")):
                assert value == "", key


# ── images ───────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("app", IMAGES)
def test_every_image_has_a_dockerfile_with_the_license(app):
    text = (ROOT / "secondwind" / "apps" / app / "Dockerfile").read_text()
    assert "LICENSE.md" in text


@pytest.mark.parametrize("app", ["bot", "collector", "backup"])
def test_program_images_run_unprivileged(app):
    text = (ROOT / "secondwind" / "apps" / app / "Dockerfile").read_text()
    assert re.search(r"^USER (?!root)\S+", text, re.M)


def test_the_backup_image_has_the_database_tools_in_the_server_version():
    text = (ROOT / "secondwind" / "apps" / "backup" / "Dockerfile").read_text()
    db = SERVICES["db"]["image"].split(":")[1].split(".")[0]
    assert f"postgres:{db}" in text


def test_the_images_job_builds_every_image_for_both_processors():
    job = WORKFLOW["jobs"]["images"]
    assert set(job["strategy"]["matrix"]["app"]) == set(IMAGES)
    text = "\n".join(str(s.get("run", "")) + str(s.get("with", "")) for s in job["steps"])
    assert "linux/amd64,linux/arm64" in text
    assert any("setup-qemu-action" in str(s.get("uses", "")) for s in job["steps"])
    assert any("setup-buildx-action" in str(s.get("uses", "")) for s in job["steps"])
    assert "github.sha" in str(job) and "latest" in text


# ── versions ─────────────────────────────────────────────────────────────────
def test_pushing_a_version_tag_runs_the_workflow():
    on = WORKFLOW[True] if True in WORKFLOW else WORKFLOW["on"]
    assert on["push"]["tags"] == ["v*"] and on["push"]["branches"] == ["main"]


def test_only_a_version_tag_moves_stable():
    for name, job in WORKFLOW["jobs"].items():
        text = "\n".join(str(s.get("run", "")) for s in job.get("steps", []))
        if name != "release":
            assert ":stable" not in text and "stable" not in text, name
    release = WORKFLOW["jobs"]["release"]
    assert "refs/tags/v" in release["if"]
    assert release["permissions"] == {"contents": "read", "packages": "write"}
    text = "\n".join(str(s.get("run", "")) for s in release["steps"])
    assert "imagetools create" in text and "stable" in text
    assert "org.opencontainers.image.version" in text and "GITHUB_REF_NAME" in text      # the version a person is told about


def test_a_version_tag_without_published_images_does_not_move_stable():
    release = WORKFLOW["jobs"]["release"]
    text = "\n".join(str(s.get("run", "")) for s in release["steps"])
    assert "imagetools inspect" in text                  # the images of the tagged commit must exist first
    assert text.index("imagetools inspect") < text.index("imagetools create")


def test_the_version_name_is_checked_before_it_is_used():
    release = WORKFLOW["jobs"]["release"]
    text = "\n".join(str(s.get("run", "")) for s in release["steps"])
    assert re.search(r"\^v\[0-9\]", text)                # v1.2.3 only


def test_release_and_images_never_run_for_pull_requests():
    for name in ("images", "release"):
        assert "pull_request" not in WORKFLOW["jobs"][name]["if"]


def test_a_version_tag_releases_the_same_images_the_commits_publish():
    assert set(WORKFLOW["jobs"]["release"]["strategy"]["matrix"]["app"]) == set(IMAGES)


# ── the installer image ──────────────────────────────────────────────────────
def _installer_dockerfile() -> str:
    return (ROOT / "secondwind" / "apps" / "installer" / "Dockerfile").read_text()


def test_the_installer_image_carries_what_it_writes_and_what_it_needs():
    text = _installer_dockerfile()
    for part in ("scripts/", "deploy/vps/compose.yml", "deploy/vps/second-wind", "docs/avatar-telegram.jpg", "LICENSE.md"):
        assert part in text, part
    assert 'ENTRYPOINT ["python3", "scripts/setup.py"]' in text


def test_the_installer_image_has_no_keys_and_no_docker_access():
    text = _installer_dockerfile()
    assert "docker.sock" not in text and "ARG " not in text and "ENV " not in text.replace("PYTHONUNBUFFERED", "")


def test_the_build_context_lets_the_installer_files_in_and_nothing_secret():
    lines = (ROOT / ".dockerignore").read_text().splitlines()
    for allowed in ("!scripts/", "!deploy/", "!docs/avatar-telegram.jpg"):
        assert allowed in lines, allowed
    assert lines[0] != "!.env" and not any(l.startswith("!.env") or l.startswith("!terraform") for l in lines)


def test_the_releases_of_the_images_do_not_wait_for_or_cancel_each_other():
    """One group for all of them lets GitHub cancel the queued ones: only one waits in a group."""
    for name in ("images", "release"):
        group = WORKFLOW["jobs"][name]["concurrency"]["group"]
        assert "matrix.app" in group, name
        assert WORKFLOW["jobs"][name]["concurrency"]["cancel-in-progress"] is False
