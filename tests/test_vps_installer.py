"""The installer for your own server: the questions, the `.env` file it writes (with everything the database
needs made up by the installer), and what a second run, a stop and a resume do. Written before the code."""

import json
import re
import stat
import sys
import uuid
from pathlib import Path

import pytest

from installer import core, guides, wizard
from installer.clouds import CLOUDS
from installer.clouds.vps import VPS, EnvFile
from installer.sources import SOURCES
from installer_fakes import FakeHttp, FakeUI

ROOT = Path(__file__).resolve().parent.parent
TYPED = ["sk-ant-TYPED-1", "garmin-TYPED-2", "123456:TYPED-3-abcdef"]


def read_env(path: Path) -> dict[str, str]:
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
    return values


class World:
    """A pretend Telegram and pretend key checks."""

    def __init__(self):
        self.photo, self.telegram_down, self.ui = False, False, None

    def http(self, method, url, headers=None, body=None):
        reply = lambda data: (200, json.dumps(data).encode())        # noqa: E731
        if url.endswith("/getMe"):
            if self.telegram_down:
                raise core.NetworkError("no route")
            return reply({"ok": True, "result": {"id": 7, "username": "vita_bot"}})
        if url.endswith("/getWebhookInfo"):
            return reply({"ok": True, "result": {"url": ""}})
        if url.endswith("/getUpdates"):
            code = re.search(r"start=(\w+)", self.ui.text).group(1)
            message = {"text": f"/start {code}", "chat": {"id": 42, "type": "private", "first_name": "Anna"}}
            return reply({"ok": True, "result": [{"message": message}]})
        if url.endswith("/getUserProfilePhotos"):
            return reply({"ok": True, "result": {"total_count": int(self.photo), "photos": []}})
        if url.endswith("/setMyProfilePhoto"):
            self.photo = True
            return reply({"ok": True, "result": True})
        return reply({})          # the key checks


def vps(tmp_path, ui=None) -> VPS:
    return VPS(ui=ui or FakeUI(), root=ROOT, directory=tmp_path / "second-wind")


def run(world, tmp_path, ui) -> VPS:
    world.ui = ui
    server = vps(tmp_path, ui)
    server.preflight()
    steps = wizard.build_steps(server, list(SOURCES.values()), ui, world.http)
    core.run_steps(steps, ui, resume=server.RESUME)
    return server


def fresh():
    #        model, second model
    return FakeUI(answers=["", ""], secrets=list(TYPED), confirms=[True])


@pytest.fixture
def world():
    return World()


# ── what is offered ──────────────────────────────────────────────────────────
def test_your_own_server_is_a_platform():
    assert CLOUDS["vps"] is VPS and VPS.TITLE == "Your own server"
    assert "gcp" in CLOUDS and next(iter(CLOUDS)) == "gcp"       # the default choice stays Google Cloud


def test_a_server_install_has_no_cloud_steps(tmp_path):
    server = vps(tmp_path)
    names = [s.name for s in wizard.build_steps(server, list(SOURCES.values()), FakeUI(), FakeHttp())]
    assert names == ["settings", "keys", "avatar"]


def test_a_server_install_polls_so_it_needs_no_webhook_secret():
    with_hook = [s.name for s in wizard.secret_specs(["claude"], list(SOURCES.values()), FakeUI(), FakeHttp())]
    polling = [s.name for s in wizard.secret_specs(["claude"], list(SOURCES.values()), FakeUI(), FakeHttp(), polling=True)]
    assert "telegram_webhook_secret" in with_hook and "telegram_webhook_secret" not in polling
    assert [n for n in with_hook if n != "telegram_webhook_secret"] == polling


# ── a fresh install ──────────────────────────────────────────────────────────
def test_a_fresh_install_writes_everything_the_programs_need(world, tmp_path):
    ui = fresh()
    server = run(world, tmp_path, ui)
    env = read_env(server.directory / ".env")
    assert env["ANTHROPIC_API_KEY"] == TYPED[0] and env["GARMIN_PERSONAL_API_KEY"] == TYPED[1]
    assert env["TELEGRAM_BOT_TOKEN"] == TYPED[2] and env["TELEGRAM_CHAT_ID"] == "42"
    assert env["DATA_SOURCES"] == "garmin" and env["LLM_VENDORS"] == "claude"
    assert "TELEGRAM_WEBHOOK_SECRET" not in env
    assert world.photo                                           # Vita's picture, like in the cloud install


def test_the_database_settings_are_made_up_by_the_installer(world, tmp_path):
    env = read_env(run(world, tmp_path, fresh()).directory / ".env")
    assert re.fullmatch(r"[0-9a-f]{48}", env["POSTGRES_PASSWORD"])            # no characters that break an address
    assert str(uuid.UUID(env["OWNER_USER_ID"])) == env["OWNER_USER_ID"]


def test_the_installer_asks_nothing_about_the_database_or_the_server(world, tmp_path):
    ui = fresh()
    run(world, tmp_path, ui)
    asked = " ".join(m for m in ui.said if m.endswith(": ") or m.endswith("? "))
    for word in ("password", "postgres", "database", "region", "project", "owner"):
        assert word not in asked.lower(), word


def test_the_files_and_the_folder_are_private(world, tmp_path):
    server = run(world, tmp_path, fresh())
    assert stat.S_IMODE((server.directory / ".env").stat().st_mode) == 0o600
    assert stat.S_IMODE(server.directory.stat().st_mode) == 0o700
    assert not [p for p in server.directory.iterdir() if p.name.startswith(".env.") or p.suffix == ".tmp"]


def test_nothing_secret_is_shown(world, tmp_path):
    ui = fresh()
    server = run(world, tmp_path, ui)
    env = read_env(server.directory / ".env")
    for value in (*TYPED, env["POSTGRES_PASSWORD"]):
        assert value not in ui.text


def test_every_question_with_a_key_shows_its_guide(world, tmp_path):
    ui = fresh()
    run(world, tmp_path, ui)
    for name in ("claude-key", "garmin-key", "telegram-bot"):
        assert guides.link(name) in ui.text, name


def test_the_compose_file_and_the_helper_are_copied_beside_it(world, tmp_path):
    server = run(world, tmp_path, fresh())
    assert (server.directory / "compose.yml").read_bytes() == (ROOT / "deploy" / "vps" / "compose.yml").read_bytes()
    helper = server.directory / "second-wind"
    assert helper.read_bytes() == (ROOT / "deploy" / "vps" / "second-wind").read_bytes()
    assert stat.S_IMODE(helper.stat().st_mode) & 0o111                           # executable


# ── again, and after a stop ──────────────────────────────────────────────────
def test_a_second_run_changes_nothing_and_asks_nothing(world, tmp_path):
    server = run(world, tmp_path, fresh())
    before = {p.name: p.read_bytes() for p in server.directory.iterdir()}
    run(world, tmp_path, FakeUI())                                # any question would fail the test
    assert {p.name: p.read_bytes() for p in server.directory.iterdir()} == before


def test_a_stop_is_resumed_without_new_passwords_or_repeated_questions(world, tmp_path):
    world.telegram_down = True
    with pytest.raises(core.Abort) as stopped:
        run(world, tmp_path, FakeUI(answers=["", ""], secrets=TYPED[:3], confirms=[False]))
    message = str(stopped.value)
    assert "same command" in message and "scripts/setup.py" not in message
    first = read_env(tmp_path / "second-wind" / ".env")
    assert first["ANTHROPIC_API_KEY"] == TYPED[0] and "TELEGRAM_BOT_TOKEN" not in first

    world.telegram_down = False
    server = run(world, tmp_path, FakeUI(secrets=[TYPED[2]], confirms=[True]))   # only the bot token is asked again
    env = read_env(server.directory / ".env")
    assert env["POSTGRES_PASSWORD"] == first["POSTGRES_PASSWORD"] and env["OWNER_USER_ID"] == first["OWNER_USER_ID"]
    assert env["TELEGRAM_CHAT_ID"] == "42" and env["ANTHROPIC_API_KEY"] == TYPED[0]


def test_a_second_model_is_stored_and_the_first_one_answers(world, tmp_path):
    ui = FakeUI(answers=["", "2"], secrets=[TYPED[0], "sk-proj-TYPED-0", *TYPED[1:]], confirms=[True])
    env = read_env(run(world, tmp_path, ui).directory / ".env")
    assert env["LLM_VENDORS"] == "claude,openai" and env["OPENAI_API_KEY"] == "sk-proj-TYPED-0"


def test_the_model_questions_are_not_asked_again_on_a_later_run(world, tmp_path):
    run(world, tmp_path, fresh())
    server = vps(tmp_path)
    server.settings(lambda: (_ for _ in ()).throw(AssertionError("asked again")))
    assert server.llm_vendors() == ["claude"]


def test_the_models_are_read_from_the_file(tmp_path):
    server = vps(tmp_path)
    assert server.llm_vendors() == ["claude"]                       # nothing written yet: the default
    server.directory.mkdir()
    EnvFile(server.directory / ".env").put("LLM_VENDORS", "openai,claude")
    assert server.llm_vendors() == ["openai", "claude"]
    EnvFile(server.directory / ".env").put("LLM_VENDORS", "openai,openai")
    with pytest.raises(core.Abort):
        server.llm_vendors()
    EnvFile(server.directory / ".env").put("LLM_VENDORS", "mistral")
    with pytest.raises(core.Abort):
        server.llm_vendors()


# ── refreshing the files of a new version ────────────────────────────────────
def test_refresh_replaces_the_programs_files_and_never_touches_the_keys(world, tmp_path):
    server = run(world, tmp_path, fresh())
    env_before = (server.directory / ".env").read_bytes()
    (server.directory / "compose.yml").write_text("services: {}\n")
    (server.directory / "second-wind").write_text("#!/bin/sh\necho old\n")
    server.refresh()
    assert (server.directory / "compose.yml").read_bytes() == (ROOT / "deploy" / "vps" / "compose.yml").read_bytes()
    assert (server.directory / "second-wind").read_bytes() == (ROOT / "deploy" / "vps" / "second-wind").read_bytes()
    assert (server.directory / ".env").read_bytes() == env_before


def test_refresh_without_an_install_is_an_error_not_a_new_install(tmp_path):
    with pytest.raises(core.Abort, match="no installation"):
        vps(tmp_path).refresh()


# ── the folder ───────────────────────────────────────────────────────────────
def test_a_folder_that_cannot_be_used_stops_the_install_with_a_reason(tmp_path):
    (tmp_path / "second-wind").write_text("a file, not a folder")
    with pytest.raises(core.Abort, match="not a folder"):
        vps(tmp_path).preflight()


def test_an_env_file_that_is_readable_by_others_is_closed(tmp_path):
    server = vps(tmp_path)
    server.directory.mkdir()
    env = server.directory / ".env"
    env.write_text("POSTGRES_PASSWORD=x\n")
    env.chmod(0o644)
    server.preflight()
    assert stat.S_IMODE(env.stat().st_mode) == 0o600


# ── the .env file ────────────────────────────────────────────────────────────
def test_env_file_put_has_read(tmp_path):
    env = EnvFile(tmp_path / ".env")
    assert not env.has("ANTHROPIC_API_KEY") and env.read("ANTHROPIC_API_KEY") == ""
    env.put("ANTHROPIC_API_KEY", "sk-ant-1")
    assert env.has("ANTHROPIC_API_KEY") and env.read("ANTHROPIC_API_KEY") == "sk-ant-1"
    env.put("ANTHROPIC_API_KEY", "sk-ant-2")
    assert env.read("ANTHROPIC_API_KEY") == "sk-ant-2"
    assert (tmp_path / ".env").read_text().count("ANTHROPIC_API_KEY") == 1


def test_an_empty_value_is_not_a_value(tmp_path):
    (tmp_path / ".env").write_text("OPENAI_API_KEY=\n")
    assert not EnvFile(tmp_path / ".env").has("OPENAI_API_KEY")


def test_the_secret_names_map_to_environment_names(tmp_path):
    env = EnvFile(tmp_path / ".env")
    for name, key in {"anthropic_api_key": "ANTHROPIC_API_KEY", "openai_api_key": "OPENAI_API_KEY",
                      "garmin_personal_api_key": "GARMIN_PERSONAL_API_KEY", "telegram_bot_token": "TELEGRAM_BOT_TOKEN",
                      "telegram_chat_id": "TELEGRAM_CHAT_ID"}.items():
        server = VPS(ui=FakeUI(), root=ROOT, directory=tmp_path)
        server.secrets.put(name, "v")
        assert server.secrets.has(name) and server.secrets.read(name) == "v" and env.read(key) == "v"


def test_comments_other_lines_and_order_survive_a_change(tmp_path):
    (tmp_path / ".env").write_text("# my notes\nSYNC_INTERVAL_HOURS=6\n\nANTHROPIC_API_KEY=old\nAUTO_UPDATE=off\n")
    EnvFile(tmp_path / ".env").put("ANTHROPIC_API_KEY", "new")
    assert (tmp_path / ".env").read_text() == "# my notes\nSYNC_INTERVAL_HOURS=6\n\nANTHROPIC_API_KEY=new\nAUTO_UPDATE=off\n"


@pytest.mark.parametrize("value", ["sk-ant-api03-ABC_def-123", "123456:AAH-abc_DEF", "a b", "a#b", "a$b", 'a"b', "a\\b"])
def test_any_ordinary_key_is_kept_exactly(tmp_path, value):
    """Docker Compose reads the file too: what the person typed must come back unchanged from there."""
    env = EnvFile(tmp_path / ".env")
    env.put("K", value)
    assert env.read("K") == value


@pytest.mark.parametrize("value", ["two\nlines", "nul\0byte", "carriage\rreturn", "it's"])
def test_a_value_that_cannot_be_stored_faithfully_is_refused_without_showing_it(tmp_path, value):
    env = EnvFile(tmp_path / ".env")
    with pytest.raises(core.Abort) as e:
        env.put("K", value)
    assert value not in str(e.value) and not (tmp_path / ".env").exists()


def test_the_write_is_whole_or_not_at_all(tmp_path, monkeypatch):
    env = EnvFile(tmp_path / ".env")
    env.put("A", "1")
    import os
    monkeypatch.setattr(os, "replace", lambda *a: (_ for _ in ()).throw(OSError("disk full")))
    with pytest.raises(OSError):
        env.put("A", "2")
    monkeypatch.undo()
    assert env.read("A") == "1" and not [p for p in tmp_path.iterdir() if p.name != ".env"]


def test_compose_reads_back_what_the_installer_wrote(tmp_path):
    """The quoting rules are the ones Docker Compose documents for .env files."""
    env = EnvFile(tmp_path / ".env")
    env.put("PLAIN", "abc-123")
    env.put("SPECIAL", "a $b #c")
    lines = (tmp_path / ".env").read_text().splitlines()
    assert "PLAIN=abc-123" in lines and "SPECIAL='a $b #c'" in lines


# ── the command line ─────────────────────────────────────────────────────────
def test_setup_py_takes_the_platform_and_the_folder():
    sys.path.insert(0, str(ROOT / "scripts"))
    import setup
    parser = setup.build_parser()
    args = parser.parse_args(["--platform", "vps", "--dir", "/work"])
    assert (args.platform, args.dir) == ("vps", "/work") and args.fn is setup.cmd_install
    args = parser.parse_args(["secrets", "--platform", "vps", "--dir", "/work", "--update", "garmin_personal_api_key"])
    assert args.update == ["garmin_personal_api_key"] and args.platform == "vps"
    args = parser.parse_args(["refresh", "--dir", "/work"])
    assert args.fn is setup.cmd_refresh


def test_refresh_from_the_command_line(world, tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    import setup
    server = run(world, tmp_path, fresh())
    (server.directory / "compose.yml").write_text("old")
    setup.main(["refresh", "--dir", str(server.directory)])
    assert (server.directory / "compose.yml").read_text() != "old"


def test_the_key_of_a_running_install_can_be_replaced(world, tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "scripts"))
    import setup
    server = run(world, tmp_path, fresh())
    monkeypatch.setattr(core, "http", world.http)
    ui = FakeUI(secrets=["sk-ant-NEW-KEY"])
    args = setup.build_parser().parse_args(["secrets", "--platform", "vps", "--dir", str(server.directory),
                                            "--update", "anthropic_api_key"])
    setup.cmd_secrets(args, ui)
    env = read_env(server.directory / ".env")
    assert env["ANTHROPIC_API_KEY"] == "sk-ant-NEW-KEY" and env["GARMIN_PERSONAL_API_KEY"] == TYPED[1]
