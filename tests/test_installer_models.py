"""The installer: which AI model, one or two, and their keys. Written before the code."""

import json

import pytest

import setup as setup_script
from installer import core, wizard
from installer.models import MODELS, openai
from installer.sources import SOURCES
from installer_fakes import FakeHttp, FakeShell, FakeStore, FakeUI
from secondwind.adapters.llm import VENDORS
from secondwind.adapters.llm.openai import TIER_MODELS
from test_installer_gcp import OWNER, TFVARS, _cloud, _new_project_shell, _tfvars

KEY = "sk-proj-VERY-SECRET"
LINK = "https://github.com/vlanty/second-wind/blob/main/docs/second-model.md"


def _error(code, kind):
    return {"error": {"message": f"message about {KEY}", "type": kind, "code": code}}


# ---- the key check ----

def test_the_installer_offers_the_vendors_the_bot_knows():
    assert tuple(MODELS) == VENDORS
    assert openai.SECRET == "openai_api_key" and "OpenAI" in openai.TITLE and openai.HELP


def test_openai_check_makes_one_tiny_request_to_the_cheapest_model():
    http = FakeHttp((200, {"status": "incomplete"}))
    assert openai.check_key(KEY, http).status == "ok"
    (sent,) = http.calls
    body = json.loads(sent["body"])
    assert sent["method"] == "POST" and sent["url"] == "https://api.openai.com/v1/responses"
    assert sent["headers"]["Authorization"] == "Bearer " + KEY and KEY not in sent["url"]
    assert body["model"] == TIER_MODELS["small"] and body["max_output_tokens"] == 16
    assert body["store"] is False and body["reasoning"] == {"effort": "none"}


@pytest.mark.parametrize("reply, status", [
    ((401, _error("invalid_api_key", "invalid_request_error")), "invalid"),
    ((429, _error("credit_balance_exhausted", "insufficient_quota")), "no_credit"),
    ((429, _error("project_spend_limit_exceeded", "insufficient_quota")), "no_credit"),
    ((429, _error("rate_limit_exceeded", "requests")), "unavailable"),
    ((403, _error("unsupported_country_region_territory", "request_forbidden")), "unavailable"),
    ((500, b"<html>"), "unavailable"),
    ((503, _error("server_is_overloaded", "service_unavailable_error")), "unavailable"),
    (core.NetworkError("no route"), "unavailable"),
])
def test_openai_check_tells_the_problems_apart(reply, status):
    result = openai.check_key(KEY, FakeHttp(reply))
    assert result.status == status and result.message and KEY not in result.message


# ---- the question ----

def test_the_first_answer_is_claude_alone_with_a_link_for_later():
    ui = FakeUI(answers=["", ""])
    assert wizard.choose_models(ui) == ["claude"]
    assert LINK in ui.text and "OpenAI" in ui.text


def test_openai_can_be_the_only_model():
    ui = FakeUI(answers=["2", ""])
    assert wizard.choose_models(ui) == ["openai"]
    assert LINK in ui.text


@pytest.mark.parametrize("answers, expected", [(["1", "2"], ["claude", "openai"]), (["2", "2"], ["openai", "claude"])])
def test_two_models_can_be_set_up_the_first_one_answers(answers, expected):
    ui = FakeUI(answers=list(answers))
    assert wizard.choose_models(ui) == expected
    assert LINK not in ui.text and "first" in ui.text.lower()     # says which one will answer


def test_the_cloud_is_chosen_without_asking_about_the_model():
    assert wizard.choose_cloud(FakeUI(answers=[""])) == "gcp"


# ---- the settings file ----

def _new(tmp_path, chosen):
    asked = []
    shell = _new_project_shell().on("run services list", out=[])
    cloud = _cloud(tmp_path, shell, FakeUI(answers=["", "", ""]))
    cloud.settings(lambda: asked.append(True) or list(chosen))
    return cloud, asked


@pytest.mark.parametrize("chosen", [["openai"], ["openai", "claude"], ["claude", "openai"]])
def test_a_new_install_writes_the_chosen_models(tmp_path, chosen):
    cloud, asked = _new(tmp_path, chosen)
    assert asked and f"llm_vendors    = {json.dumps(chosen)}" in _tfvars(tmp_path).read_text()
    assert cloud.llm_vendors() == chosen


def test_claude_alone_adds_no_setting(tmp_path):
    cloud, _ = _new(tmp_path, ["claude"])
    assert "llm_vendors" not in _tfvars(tmp_path).read_text() and cloud.llm_vendors() == ["claude"]


def test_existing_settings_are_read_and_nothing_is_asked(tmp_path):
    cloud = _cloud(tmp_path, FakeShell(), tfvars=TFVARS)
    cloud.settings(lambda: pytest.fail("asked about the model of an existing install"))
    assert cloud.llm_vendors() == ["claude"] and _tfvars(tmp_path).read_text() == TFVARS
    _tfvars(tmp_path).write_text(TFVARS + 'llm_vendors = ["openai", "claude"] # mine\n')
    assert cloud.llm_vendors() == ["openai", "claude"]


@pytest.mark.parametrize("line", ['llm_vendors = ["mistral"]', "llm_vendors = []", 'llm_vendors = ["openai",\n "claude"]'])
def test_an_unreadable_model_list_stops_instead_of_guessing(tmp_path, line):
    cloud = _cloud(tmp_path, FakeShell(), tfvars=TFVARS + line + "\n")
    if "\n" in line:
        assert cloud.llm_vendors() == ["openai", "claude"]       # a list over two lines is still a list
        return
    with pytest.raises(core.Abort) as e:
        cloud.llm_vendors()
    assert "llm_vendors" in str(e.value)


def test_a_commented_out_line_does_not_count(tmp_path):
    cloud = _cloud(tmp_path, FakeShell(), tfvars=TFVARS + '# llm_vendors = ["openai"]\n')
    assert cloud.llm_vendors() == ["claude"]


@pytest.mark.parametrize("value, expected", [("openai", ["openai"]), ("openai,claude", ["openai", "claude"]),
                                             (None, ["claude"])])
def test_lost_settings_keep_the_models_of_the_running_bot(tmp_path, value, expected):
    env = {"OWNER_USER_ID": OWNER, **({"LLM_VENDORS": value} if value else {})}
    service = {"metadata": {"name": "fitness-bot", "labels": {"cloud.googleapis.com/location": "us-central1"}},
               "spec": {"template": {"spec": {"containers": [
                   {"env": [{"name": k, "value": v} for k, v in env.items()]}]}}}}
    shell = (_new_project_shell().on("run services list", out=[service])
             .on("scheduler jobs describe", out={"schedule": "0 1 * * *"}))
    cloud = _cloud(tmp_path, shell, FakeUI(answers=[""]))
    cloud.settings(lambda: pytest.fail("the running bot already tells its model"))
    assert cloud.llm_vendors() == expected


# ---- the keys ----

class Cloud:
    def __init__(self, vendors):
        self.vendors, self.secrets = vendors, FakeStore()

    def llm_vendors(self):
        return self.vendors


@pytest.mark.parametrize("vendors, keys", [
    (["claude"], ["anthropic_api_key"]), (["openai"], ["openai_api_key"]),
    (["openai", "claude"], ["openai_api_key", "anthropic_api_key"])])
def test_only_the_chosen_models_keys_are_asked_in_order(vendors, keys):
    names = [s.name for s in wizard.secret_specs(Cloud(vendors).llm_vendors(), list(SOURCES.values()), FakeUI(),
                                                 FakeHttp())]
    assert names == [*keys, "garmin_personal_api_key", "telegram_bot_token", "telegram_chat_id",
                     "telegram_webhook_secret"]


def test_the_keys_step_waits_for_every_chosen_model():
    cloud = Cloud(["claude", "openai"])
    steps = {s.name: s for s in wizard.build_steps(cloud_with_steps(cloud), list(SOURCES.values()), FakeUI(), FakeHttp())}
    for name in ("anthropic_api_key", "garmin_personal_api_key", "telegram_bot_token", "telegram_chat_id",
                 "telegram_webhook_secret"):
        cloud.secrets.put(name, "v")
    assert not steps["keys"].done()
    cloud.secrets.put("openai_api_key", "v")
    assert steps["keys"].done()


def cloud_with_steps(cloud):
    for name in ("settings_done", "settings", "prepare_base", "images_done", "deliver_images", "deploy",
                 "first_sync_done", "first_sync", "bot_url"):
        setattr(cloud, name, lambda *a: False)
    return cloud


def test_the_secrets_command_uses_the_installed_models(monkeypatch):
    cloud = Cloud(["openai"])
    for name in ("openai_api_key", "garmin_personal_api_key", "telegram_bot_token", "telegram_chat_id",
                 "telegram_webhook_secret"):
        cloud.secrets.put(name, "old")
    monkeypatch.setattr(setup_script, "_cloud", lambda ui, key=None, args=None: cloud)
    ui = FakeUI()
    setup_script.cmd_secrets(setup_script.build_parser().parse_args(["secrets"]), ui)
    assert "openai_api_key" in ui.text and "anthropic" not in ui.text
    with pytest.raises(core.Abort):
        setup_script.cmd_secrets(
            setup_script.build_parser().parse_args(["secrets", "--update", "anthropic_api_key"]), FakeUI())
