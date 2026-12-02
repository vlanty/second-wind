"""`install.sh` (the one command) and `second-wind` (the everyday command), run with pretend `docker`, `sudo`,
`curl`, `brew` and `uname`, so that no real system is touched. Written before the code."""

import atexit
import os
import re
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
INSTALL = ROOT / "deploy" / "vps" / "install.sh"
HELPER = ROOT / "deploy" / "vps" / "second-wind"
IMAGE = "ghcr.io/vlanty/second-wind/installer"

PLAIN_TOOLS = ("sh", "mkdir", "chmod", "ln", "dirname", "readlink", "cp", "rm", "cat")

FAKE_DOCKER = """#!/bin/sh
echo "docker $*" >> "$FAKE_LOG"
if [ -n "$FAKE_SUDO_ONLY" ] && [ -z "$SUDO_ACTIVE" ]; then exit 1; fi
case "$1" in
  info) [ -n "$FAKE_NO_DAEMON" ] && exit 1; exit 0;;
  compose)
    case "$*" in
      *version*) [ -n "$FAKE_NO_COMPOSE" ] && exit 1; exit 0;;
      *"ps -q"*) echo abc123; exit 0;;
      *"run --rm"*) [ -n "$FAKE_BACKUP_FAILS" ] && exit 1; exit 0;;
    esac
    exit 0;;
  inspect) echo "${FAKE_HEALTH:-healthy}"; exit 0;;
  run) exit "${FAKE_INSTALLER_CODE:-0}";;
esac
exit 0
"""
FAKES = {
    "uname": '#!/bin/sh\ncase "$1" in -m) echo x86_64;; *) echo "${FAKE_UNAME:-Linux}";; esac\n',
    "id": '#!/bin/sh\ncase "$1" in -u) echo "${FAKE_UID:-1000}";; -g) echo "${FAKE_GID:-1000}";; *) echo uid=1000;; esac\n',
    "sudo": '#!/bin/sh\necho "sudo $*" >> "$FAKE_LOG"\nSUDO_ACTIVE=1 "$@"\n',
    "sleep": "#!/bin/sh\nexit 0\n",
    "docker-compose": '#!/bin/sh\necho "docker-compose $*" >> "$FAKE_LOG"\ncase "$*" in *"ps -q"*) echo abc123;; esac\nexit 0\n',
    "colima": '#!/bin/sh\necho "colima $*" >> "$FAKE_LOG"\nexit 0\n',
    # `curl -fsSL https://get.docker.com | sh` "installs" the pretend docker
    "curl": '#!/bin/sh\necho "curl $*" >> "$FAKE_LOG"\n'
            'echo \'echo docker-install-script-ran >> "$FAKE_LOG"; cp "$FAKE_DOCKER_SRC" "$FAKE_BIN/docker"; '
            'chmod +x "$FAKE_BIN/docker"\'\n',
    "brew": '#!/bin/sh\necho "brew $*" >> "$FAKE_LOG"\ncp "$FAKE_DOCKER_SRC" "$FAKE_BIN/docker"\nchmod +x "$FAKE_BIN/docker"\n',
}


class Box:
    """A pretend machine in a temporary folder."""

    def __init__(self, tmp_path: Path, with_docker=True, with_brew=False):
        # A short path of its own: the name of a test in the path would make words such as "sudo" or "pull" match.
        tmp_path = Path(tempfile.mkdtemp(prefix="sw"))
        atexit.register(shutil.rmtree, tmp_path, ignore_errors=True)
        self.tmp = tmp_path
        self.bin, self.home, self.dir = tmp_path / "bin", tmp_path / "home", tmp_path / "install"
        self.tools, self.target = tmp_path / "tools", tmp_path / "usr-local-bin"
        self.log_file, self.tty = tmp_path / "log", tmp_path / "tty"
        for d in (self.bin, self.tools, self.home, self.target):
            d.mkdir()
        # The machine has only the plain tools the scripts use: a real docker, sudo or curl of the computer
        # that runs the tests (a CI runner has Docker) must never be found.
        for tool in PLAIN_TOOLS:
            real = shutil.which(tool)
            assert real, f"the tests need {tool}"
            (self.tools / tool).symlink_to(real)
        self.docker_src = tmp_path / "docker-template"
        self.docker_src.write_text(FAKE_DOCKER)
        for name, text in FAKES.items():
            if name == "brew" and not with_brew:
                continue
            self._write(name, text)
        if with_docker:
            self._write("docker", FAKE_DOCKER)
        self.log_file.write_text("")
        self.tty.write_text("")

    def _write(self, name, text):
        path = self.bin / name
        path.write_text(text)
        path.chmod(0o755)

    def answers(self, *lines):
        self.tty.write_text("".join(f"{line}\n" for line in lines))

    def run(self, script, *args, env=None):
        full = {"PATH": f"{self.bin}:{self.tools}", "HOME": str(self.home), "SECOND_WIND_DIR": str(self.dir),
                "SECOND_WIND_TTY": str(self.tty), "SECOND_WIND_BIN": str(self.target), "SECOND_WIND_WAIT": "10",
                "FAKE_LOG": str(self.log_file), "FAKE_BIN": str(self.bin), "FAKE_DOCKER_SRC": str(self.docker_src),
                **(env or {})}
        return subprocess.run(["sh", str(script), *args], env=full, capture_output=True, text=True, timeout=60)

    @property
    def log(self) -> list[str]:
        return self.log_file.read_text().splitlines()

    def ran(self, program: str) -> bool:
        """Whether a command that starts with this program was run."""
        return any(line.split(" ", 1)[0] == program for line in self.log)

    def index(self, *words, start=0) -> int:
        """The first logged command that contains all these words, or -1."""
        for i, line in enumerate(self.log[start:], start):
            if all(w in line for w in words):
                return i
        return -1


@pytest.fixture
def box(tmp_path):
    return Box(tmp_path)


def say(result) -> str:
    return result.stdout + result.stderr


# ── install.sh: a machine that has Docker ────────────────────────────────────
def test_with_docker_it_asks_the_installer_container_then_starts_and_waits_for_the_bot(box):
    result = box.run(INSTALL)
    assert result.returncode == 0, say(result)
    info, compose, run, up, health = (box.index("docker info"), box.index("compose", "version"),
                                      box.index("docker run"), box.index("compose", "up -d"),
                                      box.index("docker inspect"))
    assert -1 < info < compose < run < up < health
    line = box.log[run]
    for part in ("--rm", "-it", "--user 1000:1000", f"-v {box.dir}:/work", f"{IMAGE}:stable", "--platform vps", "--dir /work"):
        assert part in line, part
    assert f"-f {box.dir}/compose.yml" in box.log[up]
    assert "/start" in say(result) and "second-wind status" in say(result)


def test_the_installer_container_runs_as_the_person_so_the_files_are_theirs(box):
    box.run(INSTALL, env={"FAKE_UID": "501", "FAKE_GID": "20"})
    assert "--user 501:20" in box.log[box.index("docker run")]


def test_the_version_can_be_chosen(box):
    box.run(INSTALL, env={"SECOND_WIND_VERSION": "v0.1.0"})
    assert f"{IMAGE}:v0.1.0" in box.log[box.index("docker run")]


def test_the_install_folder_is_private(box):
    box.run(INSTALL)
    assert stat.S_IMODE(box.dir.stat().st_mode) == 0o700


def test_the_helper_command_is_put_on_the_path_when_it_can_be(box):
    (box.dir).mkdir()
    (box.dir / "second-wind").write_text("#!/bin/sh\n")                  # the installer container writes it
    box.run(INSTALL)
    link = box.target / "second-wind"
    assert link.is_symlink() and os.readlink(link) == str(box.dir / "second-wind")


def test_when_the_path_is_not_writable_it_says_how_to_run_the_command(box):
    box.dir.mkdir()
    (box.dir / "second-wind").write_text("#!/bin/sh\n")
    box.target.chmod(0o500)
    result = box.run(INSTALL, env={"SECOND_WIND_NO_SUDO": "1"})
    assert result.returncode == 0 and f"{box.dir}/second-wind status" in say(result)


def test_a_second_run_goes_through_the_same_steps_and_keeps_what_is_there(box):
    box.dir.mkdir()
    (box.dir / ".env").write_text("KEEP=me\n")
    assert box.run(INSTALL).returncode == 0
    assert (box.dir / ".env").read_text() == "KEEP=me\n"
    assert box.index("docker run") > -1


def test_the_installer_container_failing_stops_before_anything_is_started(box):
    result = box.run(INSTALL, env={"FAKE_INSTALLER_CODE": "1"})
    assert result.returncode != 0 and box.index("compose", "up -d") == -1
    assert "same command" in say(result)


def test_a_bot_that_does_not_come_up_is_reported_with_where_to_look(box):
    result = box.run(INSTALL, env={"FAKE_HEALTH": "starting"})
    assert result.returncode != 0
    assert "second-wind logs" in say(result) and "/start" not in say(result)


def test_it_needs_a_terminal_to_ask_questions(box):
    result = box.run(INSTALL, env={"SECOND_WIND_TTY": str(box.tmp / "no-terminal")})
    assert result.returncode != 0 and "terminal" in say(result).lower() and box.index("docker run") == -1


# ── install.sh: no Docker ────────────────────────────────────────────────────
def test_without_docker_it_says_what_it_would_install_and_stops_on_no(tmp_path):
    box = Box(tmp_path, with_docker=False)
    box.answers("n")
    result = box.run(INSTALL)
    out = say(result)
    assert result.returncode != 0
    assert "get.docker.com" in out and "Docker" in out and "nothing" in out.lower()
    assert not box.ran("curl") and not box.ran("sudo") and box.index("docker run") == -1


def test_without_docker_a_yes_installs_it_with_the_official_script_then_goes_on(tmp_path):
    box = Box(tmp_path, with_docker=False)
    box.answers("y")
    result = box.run(INSTALL)
    assert result.returncode == 0, say(result)
    curl = box.index("curl")
    assert "-fsSL https://get.docker.com" in box.log[curl]
    assert box.index("sudo sh") > -1                              # not root: the script runs with sudo
    assert curl < box.index("docker-install-script-ran") < box.index("docker run")


def test_as_root_no_sudo_is_used(tmp_path):
    box = Box(tmp_path, with_docker=False)
    box.answers("y")
    box.run(INSTALL, env={"FAKE_UID": "0"})
    assert not box.ran("sudo") and box.index("docker-install-script-ran") > -1


def test_nothing_but_the_official_docker_script_is_downloaded():
    text = INSTALL.read_text()
    downloads = re.findall(r"^\s*(?:[^#\n]*\|\s*)?curl\b[^\n]*", text, re.M)          # `curl` run as a command
    assert downloads and all("get.docker.com" in line for line in downloads)
    assert "eval " not in text and "wget" not in text


def test_on_a_mac_docker_comes_from_homebrew_with_colima_after_a_yes(tmp_path):
    box = Box(tmp_path, with_docker=False, with_brew=True)
    box.answers("y")
    result = box.run(INSTALL, env={"FAKE_UNAME": "Darwin"})
    assert result.returncode == 0, say(result)
    assert box.index("brew install") > -1 and "colima" in box.log[box.index("brew install")]
    assert box.index("colima start") > box.index("brew install") and not box.ran("curl")


def test_on_a_mac_without_homebrew_it_points_to_docker_desktop_and_installs_nothing(tmp_path):
    box = Box(tmp_path, with_docker=False)
    result = box.run(INSTALL, env={"FAKE_UNAME": "Darwin"})
    out = say(result)
    assert result.returncode != 0 and "Docker Desktop" in out and not box.ran("curl") and not box.ran("brew")


def test_on_windows_it_points_to_wsl(tmp_path):
    box = Box(tmp_path)
    result = box.run(INSTALL, env={"FAKE_UNAME": "MINGW64_NT-10.0"})
    out = say(result)
    assert result.returncode != 0 and "WSL" in out and "install-vps.md" in out and box.log == []


def test_another_system_is_named_and_left_alone(tmp_path):
    box = Box(tmp_path)
    result = box.run(INSTALL, env={"FAKE_UNAME": "FreeBSD"})
    assert result.returncode != 0 and "FreeBSD" in say(result) and "Linux" in say(result) and box.log == []


# ── install.sh: Docker that is not quite ready ───────────────────────────────
def test_docker_that_needs_sudo_is_used_with_sudo(box):
    result = box.run(INSTALL, env={"FAKE_SUDO_ONLY": "1"})
    assert result.returncode == 0, say(result)
    assert box.index("sudo docker run") > -1 and box.index("sudo docker compose", "up -d") > -1


def test_docker_that_is_not_running_is_explained(box):
    result = box.run(INSTALL, env={"FAKE_NO_DAEMON": "1"})
    assert result.returncode != 0 and "not running" in say(result).lower() and box.index("docker run") == -1


def test_the_old_compose_command_is_used_when_the_plugin_is_missing(box):
    result = box.run(INSTALL, env={"FAKE_NO_COMPOSE": "1"})
    assert result.returncode == 0, say(result)
    assert box.index("docker-compose", "up -d") > -1


def test_no_compose_at_all_is_explained(box):
    (box.bin / "docker-compose").unlink()
    result = box.run(INSTALL, env={"FAKE_NO_COMPOSE": "1"})
    assert result.returncode != 0 and "compose" in say(result).lower() and box.index("docker run") == -1


# ── both scripts are plain sh ────────────────────────────────────────────────
@pytest.mark.parametrize("script", [INSTALL, HELPER])
def test_the_script_is_valid_posix_sh(script):
    assert script.read_text().startswith("#!/bin/sh\n")
    assert subprocess.run(["sh", "-n", str(script)], capture_output=True).returncode == 0
    assert "set -eu" in script.read_text()
    assert "bash" not in script.read_text().split("\n", 1)[0]


# ── second-wind ──────────────────────────────────────────────────────────────
@pytest.fixture
def home(box):
    box.dir.mkdir()
    (box.dir / "compose.yml").write_text("name: second-wind\n")
    (box.dir / ".env").write_text("POSTGRES_PASSWORD=x\n")
    (box.dir / "second-wind").write_bytes(HELPER.read_bytes())
    (box.dir / "second-wind").chmod(0o755)
    return box


def helper(home, *args, env=None):
    return home.run(home.dir / "second-wind", *args, env=env)


def compose(home, *words) -> int:
    return home.index("compose", f"-f {home.dir}/compose.yml", *words)


def test_it_lists_its_commands_without_arguments_and_on_help(home):
    for args in ((), ("help",)):
        result = helper(home, *args)
        for command in ("status", "logs", "update", "key", "backup", "restart", "uninstall"):
            assert command in say(result), (args, command)
    assert home.log == []                                              # help runs nothing


def test_an_unknown_command_is_refused_with_the_list(home):
    result = helper(home, "fly")
    assert result.returncode == 2 and "status" in say(result) and home.log == []


def test_status_shows_the_services_and_whether_the_bot_is_healthy(home):
    result = helper(home, "status")
    assert result.returncode == 0 and compose(home, "ps") > -1
    assert "bot" in say(result)


def test_logs_default_to_the_bot_and_can_follow(home):
    helper(home, "logs")
    assert compose(home, "logs", "--tail 100", "bot") > -1
    helper(home, "logs", "collector", "-f")
    assert compose(home, "logs", "-f", "collector") > -1


@pytest.mark.parametrize("name", ["updater; rm -rf /", "../x", "db password", "nope"])
def test_logs_of_a_name_that_is_no_service_are_refused(home, name):
    result = helper(home, "logs", name)
    assert result.returncode == 2 and compose(home, "logs") == -1


def test_update_makes_a_copy_refreshes_the_files_then_pulls_and_restarts(home):
    result = helper(home, "update")
    assert result.returncode == 0, say(result)
    backup = compose(home, "run", "--rm", "backup", "once")
    pull_installer = home.index("docker pull", f"{IMAGE}:stable")
    refresh = home.index("docker run", f"{IMAGE}:stable", "refresh", "--dir /work")
    pull = compose(home, "pull")
    up = compose(home, "up -d")
    assert -1 < backup < pull_installer < refresh < pull < up


def test_update_stops_when_the_copy_fails(home):
    result = helper(home, "update", env={"FAKE_BACKUP_FAILS": "1"})
    assert result.returncode != 0 and compose(home, "pull") == -1 and compose(home, "up -d") == -1
    assert "copy" in say(result).lower()


def test_backup_runs_the_copy_now(home):
    result = helper(home, "backup")
    assert compose(home, "run", "--rm", "--no-deps", "backup", "python", "-m", "secondwind.apps.backup.main", "once") > -1
    assert result.returncode == 0 and "/backup" in say(result)


def test_restart_restarts_everything_or_one_service(home):
    helper(home, "restart")
    assert compose(home, "restart") > -1
    helper(home, "restart", "bot")
    assert compose(home, "restart", "bot") > -1
    assert helper(home, "restart", "x;y").returncode == 2


@pytest.mark.parametrize("name", ["anthropic_api_key", "openai_api_key", "garmin_personal_api_key", "telegram_bot_token"])
def test_key_replaces_one_key_through_the_installer_and_restarts_the_programs(home, name):
    result = helper(home, "key", name)
    assert result.returncode == 0, say(result)
    run = home.index("docker run", "-it", f"{IMAGE}:stable", "secrets", "--platform vps", "--dir /work", f"--update {name}")
    assert run > -1 and f"-v {home.dir}:/work" in home.log[run] and "--user 1000:1000" in home.log[run]
    assert compose(home, "restart", "bot", "collector") > run


@pytest.mark.parametrize("name", ["", "foo", "anthropic_api_key; rm -rf /", "../.env", "TELEGRAM_CHAT_ID"])
def test_a_key_name_that_is_not_one_is_refused_before_anything_runs(home, name):
    result = helper(home, "key", *([name] if name else []))
    assert result.returncode == 2 and home.log == []
    assert "anthropic_api_key" in say(result)                          # it shows the names that are valid


def test_uninstall_asks_and_a_no_removes_nothing(home):
    home.answers("n")
    result = helper(home, "uninstall")
    assert result.returncode != 0 and compose(home, "down") == -1


def test_uninstall_stops_and_removes_the_programs_but_keeps_the_data(home):
    home.answers("y")
    result = helper(home, "uninstall")
    assert result.returncode == 0 and compose(home, "down") > -1
    assert not any(" -v" in line or "--volumes" in line for line in home.log if "down" in line)
    assert (home.dir / ".env").exists()
    assert "data" in say(result).lower() and "--delete-data" in say(result)


def test_deleting_the_data_needs_the_exact_phrase(home):
    home.answers("y", "yes please")
    assert helper(home, "uninstall", "--delete-data").returncode != 0
    assert compose(home, "down") == -1
    home.answers("y", "delete my data")
    result = helper(home, "uninstall", "--delete-data")
    assert result.returncode == 0
    assert any("down" in line and ("-v" in line.split() or "--volumes" in line) for line in home.log)


def test_it_can_be_run_through_a_link_from_anywhere(home):
    link = home.target / "second-wind"
    link.symlink_to(home.dir / "second-wind")
    result = home.run(link, "status", env={"PWD": "/"})
    assert result.returncode == 0 and compose(home, "ps") > -1


def test_a_folder_without_an_installation_is_explained(box):
    (box.dir).mkdir()
    (box.dir / "second-wind").write_bytes(HELPER.read_bytes())
    result = box.run(box.dir / "second-wind", "status")
    assert result.returncode != 0 and "compose.yml" in say(result) and box.log == []


def test_the_helper_uses_sudo_and_the_old_compose_like_the_installer(home):
    helper(home, "status", env={"FAKE_SUDO_ONLY": "1"})
    assert home.index("sudo docker compose", "ps") > -1
    home.log_file.write_text("")
    helper(home, "status", env={"FAKE_NO_COMPOSE": "1"})
    assert home.index("docker-compose", f"-f {home.dir}/compose.yml", "ps") > -1


def test_the_commands_are_those_the_instruction_lists():
    for lang in ("", "ru/"):
        text = (ROOT / "docs" / f"{lang}install-vps.md").read_text(encoding="utf-8")
        for command in ("status", "logs", "update", "key", "backup", "restart", "uninstall"):
            assert f"second-wind {command}" in text, (lang, command)


def test_the_pretend_machine_has_no_real_docker_sudo_curl_or_brew(tmp_path):
    box = Box(tmp_path, with_docker=False)
    path = f"{box.bin}:{box.tools}"
    for program in ("docker", "docker-compose", "brew", "colima"):
        assert shutil.which(program, path=path) is None or program in ("docker-compose", "colima"), program
    for program in ("sudo", "curl", "uname", "id"):
        found = shutil.which(program, path=path)
        assert found and Path(found).parent == box.bin, program          # only the pretend ones
