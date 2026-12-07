"""The installer's common part: resumable steps, questions, secrets, module boundaries.
Written before the code."""

import re
from pathlib import Path

import pytest

from installer import clouds, core, models, sources, wizard
from installer_fakes import FakeStore, FakeUI

INSTALLER = Path(__file__).resolve().parent.parent / "scripts" / "installer"


def _step(name, log, done=False, fail=False):
    def run():
        log.append(name)
        if fail:
            raise core.Abort("boom")
    return core.Step(name, name.title(), done=lambda: done, run=run)


def test_done_steps_are_skipped():
    log = []
    core.run_steps([_step("a", log, done=True), _step("b", log)], FakeUI())
    assert log == ["b"]


def test_a_failure_stops_the_run_and_says_how_to_resume():
    log, ui = [], FakeUI()
    with pytest.raises(core.Abort) as e:
        core.run_steps([_step("a", log), _step("b", log, fail=True), _step("c", log)], ui)
    assert log == ["a", "b"]
    assert "B" in str(e.value) and "boom" in str(e.value) and "setup.py" in str(e.value)


def test_progress_is_not_kept_in_a_file(tmp_path, monkeypatch):
    """A second run asks reality (done()), not a note from the first run."""
    monkeypatch.chdir(tmp_path)
    core.run_steps([_step("a", [])], FakeUI())
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("default, answer, expected", [(False, None, False), (True, None, True),
                                                        (False, True, True), (True, False, False)])
def test_confirm_takes_the_default_on_enter(default, answer, expected):
    assert FakeUI(confirms=[answer]).confirm("Go?", default=default) is expected


def test_choose_returns_the_key_and_repeats_on_a_wrong_number():
    ui = FakeUI(answers=["7", "x", "2"])
    assert ui.choose("Pick", [("a", "A"), ("b", "B")]) == "b"


# ---- collecting a secret ----

def _spec(*results, **kw):
    queue = list(results)
    return core.SecretSpec("key", "where to get it", check=lambda value: queue.pop(0), **kw)


OK, BAD, EMPTY, DOWN = (core.Check(s) for s in ("ok", "invalid", "no_credit", "unavailable"))


def test_a_stored_secret_is_not_asked_again():
    store = FakeStore(key="old")
    core.collect_secret(FakeUI(), store, _spec())
    assert store.values == {"key": "old"}


def test_update_asks_again():
    store = FakeStore(key="old")
    core.collect_secret(FakeUI(secrets=["new"]), store, _spec(OK), update=True)
    assert store.values == {"key": "new"}


def test_a_wrong_key_is_asked_again_and_never_stored():
    store, ui = FakeStore(), FakeUI(secrets=["wrong-key-1", "good-key-2"])
    core.collect_secret(ui, store, _spec(BAD, OK))
    assert store.values == {"key": "good-key-2"}


def test_no_credit_checks_the_same_key_again_after_confirmation():
    store, ui = FakeStore(), FakeUI(secrets=["good-key"], confirms=[True])
    core.collect_secret(ui, store, _spec(EMPTY, OK))
    assert store.values == {"key": "good-key"}


@pytest.mark.parametrize("result", [EMPTY, DOWN])
def test_giving_up_on_a_check_stores_nothing(result):
    store = FakeStore()
    with pytest.raises(core.Abort):
        core.collect_secret(FakeUI(secrets=["k"], confirms=[False]), store, _spec(result))
    assert store.values == {}


def test_an_unreachable_service_can_be_retried():
    store = FakeStore()
    core.collect_secret(FakeUI(secrets=["k"], confirms=[True]), store, _spec(DOWN, OK))
    assert store.values == {"key": "k"}


def test_a_generated_secret_is_not_asked():
    store = FakeStore()
    core.collect_secret(FakeUI(), store, core.SecretSpec("hook", "", generate=lambda: "random-value"))
    assert store.values == {"hook": "random-value"}


def test_secret_values_never_reach_the_screen():
    ui = FakeUI(secrets=["SECRET-ONE", "SECRET-TWO"], confirms=[True])
    core.collect_secret(ui, FakeStore(), _spec(BAD, EMPTY, OK))
    assert "SECRET-" not in ui.text


# ---- modules ----

def test_registries_hold_only_what_is_ready():
    assert list(clouds.CLOUDS) == ["gcp", "vps"]
    assert list(models.MODELS) == ["claude", "openai", "gemini"]
    assert list(sources.SOURCES) == ["garmin"]


@pytest.mark.parametrize("name", ["core.py", "wizard.py", "telegram.py"])
def test_common_code_knows_no_cloud_model_or_source(name):
    text = (INSTALLER / name).read_text(encoding="utf-8")
    assert not re.search(r"gcloud|terraform|firestore|bigquery|anthropic|claude|garmin", text, re.I)


def test_the_installer_needs_only_the_standard_library():
    """It runs on a fresh machine before anything is installed."""
    third_party = re.compile(r"^\s*(from|import)\s+(requests|yaml|anthropic|google|secondwind|telegram)\b", re.M)
    files = [*INSTALLER.rglob("*.py"), INSTALLER.parent / "setup.py"]
    assert [f.name for f in files if third_party.search(f.read_text(encoding="utf-8"))] == []


# ---- the order of the wizard ----

class _Cloud:
    def __init__(self, log):
        self.log, self.secrets = log, FakeStore()

    def __getattr__(self, name):
        if name.endswith("_done"):
            return lambda: False
        return lambda *a, **k: self.log.append(name)


def test_steps_run_in_the_agreed_order():
    log: list[str] = []
    steps = wizard.build_steps(_Cloud(log), [sources.SOURCES["garmin"]], FakeUI())
    assert [s.name for s in steps] == ["settings", "base", "keys", "images", "deploy", "webhook", "avatar", "first_sync"]


def test_the_cloud_and_the_model_are_chosen_first():
    ui = FakeUI(answers=[""])                       # the models are asked with the settings
    assert wizard.choose_cloud(ui) == "gcp"


def test_every_secret_the_cloud_creates_is_collected():
    """The Terraform lists of secrets and the modules' secrets cannot drift apart."""
    main = (INSTALLER.parent.parent / "terraform" / "main.tf").read_text(encoding="utf-8")
    declared = set(re.findall(r'"(\w+_(?:token|id|key|secret))"', main))
    specs = wizard.secret_specs(list(models.MODELS), [sources.SOURCES["garmin"]], FakeUI(), http=None,
                                keyless=clouds.CLOUDS["gcp"].KEYLESS_MODELS)     # Gemini: Vertex AI, no key
    assert {s.name for s in specs} == declared
    names = [s.name for s in specs]
    assert names.index("telegram_bot_token") < names.index("telegram_chat_id")   # the chat is found with the token


def test_the_old_commands_still_work():
    import setup
    parser = setup.build_parser()
    assert parser.parse_args([]).cmd is None                                      # no command: the whole wizard
    for cmd in ("config", "secrets", "webhook"):
        assert parser.parse_args([cmd]).cmd == cmd
    assert parser.parse_args(["secrets", "--update", "garmin_personal_api_key"]).update == ["garmin_personal_api_key"]


def _avatar_step(http):
    cloud = _Cloud([])
    cloud.secrets = FakeStore(telegram_bot_token="123:abc")
    steps = wizard.build_steps(cloud, [sources.SOURCES["garmin"]], FakeUI(), http)
    return next(s for s in steps if s.name == "avatar")


@pytest.mark.parametrize("failure", [(400, b'{"ok": false, "description": "no"}'), core.NetworkError("down")])
def test_a_photo_that_cannot_be_set_does_not_stop_the_installation(failure):
    def http(*_args):
        if isinstance(failure, Exception):
            raise failure
        return failure

    step = _avatar_step(http)
    assert step.done() is False
    step.run()                       # no exception: the picture is only decoration


def test_the_bot_picture_is_a_jpeg_in_the_repository():
    assert wizard.AVATAR.is_file() and wizard.AVATAR.read_bytes()[:3] == b"\xff\xd8\xff"
