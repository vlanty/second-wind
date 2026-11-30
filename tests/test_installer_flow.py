"""The whole installation against a pretend cloud that remembers what was done to it: a fresh
install, a second run that changes nothing, and a stop in the middle followed by a resume."""

import json
import re
from pathlib import Path

import pytest

from installer import core, wizard
from installer.clouds import gcp
from installer.sources import SOURCES
from installer_fakes import FakeUI

SHA = "c" * 40
TYPED = ["sk-ant-TYPED-1", "garmin-TYPED-2", "123456:TYPED-3-abcdef"]


class Cloud:
    """The state of a pretend Google account, changed only by commands."""

    def __init__(self):
        self.projects, self.billing, self.bucket = [], False, False
        self.applied: set[str] = set()
        self.secrets: dict[str, str] = {}
        self.images: dict[str, str] = {}
        self.running = None
        self.synced = False
        self.copy_works = True
        self.photo = False
        self.commands: list[str] = []
        self.webhook = ""
        self.chat_code = None

    def shell(self, argv, input=None, stream=False):
        line = " ".join(argv)
        self.commands.append(line)
        ok = lambda out="": core.Result(0, out if isinstance(out, str) else json.dumps(out))   # noqa: E731
        no = lambda err: core.Result(1, "", err)                                                # noqa: E731
        words = [a for a in argv[1:] if not a.startswith("-")]
        if argv[0] == "git":
            return ok(SHA)
        if argv[0] == "terraform":
            return self.terraform(argv, ok)
        if words[:2] == ["config", "get-value"] or words[:2] == ["services", "enable"]:
            return ok()
        if words[:2] == ["projects", "list"]:
            return ok([{"projectId": p} for p in self.projects])
        if words[:2] == ["projects", "create"]:
            self.projects.append(words[2])
            return ok()
        if words[:3] == ["billing", "projects", "describe"]:
            return ok({"billingEnabled": self.billing})
        if words[:3] == ["billing", "accounts", "list"]:
            return ok([{"name": "billingAccounts/AAA", "displayName": "Card"}])
        if words[:3] == ["billing", "projects", "link"]:
            self.billing = True
            return ok()
        if words[:3] == ["run", "services", "list"]:
            return ok([])
        if words[:3] == ["storage", "buckets", "describe"]:
            return ok() if self.bucket else no("not found: 404")
        if words[:2] == ["storage", "buckets"]:
            self.bucket = True
            return ok()
        if words[:2] == ["secrets", "versions"]:
            if words[2] == "list":
                return ok("1" if words[3] in self.secrets else "")
            if words[2] == "add":
                self.secrets[words[3]] = input
                return ok()
            return ok(self.secrets[re.search(r"--secret=(\S+)", line).group(1)])
        if words[:2] == ["auth", "print-access-token"]:
            return ok("ACCESS-TOKEN")
        if words[:3] == ["artifacts", "docker", "images"]:
            ref = words[4]
            return ok({"image_summary": {"digest": self.images[ref]}}) if ref in self.images else no("not found")
        if words[:3] == ["run", "services", "describe"]:
            return ok({"status": {"latestReadyRevisionName": "r1"}}) if self.running else no("Cannot find service")
        if words[:3] == ["run", "revisions", "describe"]:
            return ok({"status": {"imageDigest": f"bot@{self.running}"}})
        if words[:4] == ["run", "jobs", "executions", "list"]:
            return ok([{"status": {"succeededCount": 1}}] if self.synced else [])
        if words[:3] == ["run", "jobs", "execute"]:
            self.synced = True
            return ok()
        raise AssertionError(f"unexpected command: {line}")

    def find(self, source, tag):
        return source

    def copy(self, image, target, tags, credentials, say):
        if not self.copy_works:
            raise core.Abort("connection refused")
        for tag in tags:
            self.images[f"{target}:{tag}"] = "sha256:" + SHA

    def terraform(self, argv, ok):
        command = argv[2]
        if command == "plan":
            scope = "base" if any(a.startswith("-target") for a in argv) else "all"
            self._planned = scope
            return core.Result(0 if scope in self.applied else 2)
        if command == "show":
            return ok({"resource_changes": [{"address": "x.y", "change": {"actions": ["create"]}}]})
        if command == "apply":
            self.applied.add(self._planned)
            if self._planned == "all":
                self.running = self.images[f"europe-west3-docker.pkg.dev/{self.projects[0]}/fitness-ai/bot:latest"]
            return ok()
        if command == "output":
            return ok("https://bot.example")
        return ok()

    def http(self, method, url, headers=None, body=None):
        reply = lambda data: (200, json.dumps(data).encode())        # noqa: E731
        if url.endswith("/getMe"):
            return reply({"ok": True, "result": {"id": 7, "username": "vita_bot"}})
        if url.endswith("/getWebhookInfo"):
            return reply({"ok": True, "result": {"url": self.webhook}})
        if url.endswith("/getUpdates"):
            code = re.search(r"start=(\w+)", self.ui.text).group(1)
            message = {"text": f"/start {code}", "chat": {"id": 42, "type": "private", "first_name": "Anna"}}
            return reply({"ok": True, "result": [{"message": message}]})
        if url.endswith("/setWebhook"):
            self.webhook = "https://bot.example/webhook"
            return reply({"ok": True, "result": True})
        if url.endswith("/getUserProfilePhotos"):
            return reply({"ok": True, "result": {"total_count": int(self.photo), "photos": []}})
        if url.endswith("/setMyProfilePhoto"):
            self.photo = True
            return reply({"ok": True, "result": True})
        return reply({})          # the key checks


def _run(world, tmp_path, ui):
    world.ui = ui
    cloud = gcp.GCP(world.shell, ui, tmp_path, home=tmp_path / "home", sleep=lambda _s: None,
                    transfer=world)
    core.run_steps(wizard.build_steps(cloud, list(SOURCES.values()), ui, world.http), ui)


def _fresh_answers():
    #        project id, region, schedule, model, second model
    return FakeUI(answers=["my-project", "", "", "", ""], secrets=list(TYPED),
                  # create project, billing, bucket, base plan, chat, full plan
                  confirms=[True, True, True, True, True, True])


@pytest.fixture
def world(tmp_path):
    (tmp_path / "terraform").mkdir()
    return Cloud()


def test_a_fresh_install_runs_to_the_end_and_a_second_run_changes_nothing(world, tmp_path):
    ui = _fresh_answers()
    _run(world, tmp_path, ui)
    assert world.synced and world.webhook and world.running and world.photo
    assert world.secrets["telegram_chat_id"] == "42" and len(world.secrets) == 5
    everything = ui.text + "\n".join(world.commands) + (tmp_path / "terraform" / "terraform.tfvars").read_text()
    for value in ["ACCESS-TOKEN", *TYPED, world.secrets["telegram_webhook_secret"]]:
        assert value not in everything

    before = len(world.commands)
    _run(world, tmp_path, FakeUI())                      # any question would fail the test
    changing = re.compile(r" (create|add|link|execute|update|apply) ")
    assert [c for c in world.commands[before:] if changing.search(c)] == []


def test_a_stop_in_the_middle_is_continued_without_repeating(world, tmp_path):
    world.copy_works = False
    with pytest.raises(core.Abort) as e:
        _run(world, tmp_path, _fresh_answers())
    assert "setup.py" in str(e.value) and not world.running
    owner = (tmp_path / "terraform" / "terraform.tfvars").read_text()

    world.copy_works = True
    before = len(world.commands)
    _run(world, tmp_path, FakeUI(confirms=[True]))       # only the full plan is left to confirm
    again = world.commands[before:]
    assert world.synced and (tmp_path / "terraform" / "terraform.tfvars").read_text() == owner
    assert not any("projects create" in c or "versions add" in c or "buckets create" in c for c in again)


def test_a_fresh_install_with_two_models_stores_both_keys(world, tmp_path):
    ui = FakeUI(answers=["my-project", "", "", "2", "2"], secrets=["sk-proj-TYPED-0", *TYPED],
                confirms=[True, True, True, True, True, True])
    _run(world, tmp_path, ui)
    assert world.synced and world.secrets["openai_api_key"] == "sk-proj-TYPED-0"
    assert world.secrets["anthropic_api_key"] == TYPED[0] and len(world.secrets) == 6
    assert 'llm_vendors    = ["openai", "claude"]' in (tmp_path / "terraform" / "terraform.tfvars").read_text()
    assert "sk-proj-TYPED-0" not in ui.text + "\n".join(world.commands)
