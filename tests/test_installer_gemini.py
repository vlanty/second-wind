"""The installer and Gemini. In Google Cloud nothing is typed: the bot reaches Vertex AI under its own
service account, and the installer checks once that the project may call the models. On a server a
Gemini API key is typed, and only a key of a project with billing is accepted: an unpaid key lets Google
use the data to improve its products. Written before the code."""

import json

import pytest

from installer import core, guides, wizard
from installer.clouds.gcp import GCP
from installer.clouds.vps import VPS
from installer.models import MODELS, gemini
from installer.sources import SOURCES
from installer_fakes import FakeHttp, FakeShell, FakeStore, FakeUI
from secondwind.adapters.llm.gemini import TIER_MODELS
from test_installer_gcp import TFVARS, _cloud, _tf
from test_vps_installer import World, read_env, run

KEY = "AIzaSy-VERY-SECRET-key"
TOKEN = "ya29.VERY-SECRET-token"


def _error(status, code, message="something", reason=None):
    details = [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": reason}] if reason else []
    return {"error": {"code": code, "status": status, "message": f"{message} {KEY}", "details": details}}


# ---- the model in the installer ----

def test_gemini_is_offered_with_its_key_and_guide():
    assert "gemini" in MODELS and "Gemini" in gemini.TITLE
    assert gemini.SECRET == "gemini_api_key" and gemini.GUIDE == "gemini-key" and gemini.GUIDE in guides.GUIDES
    assert "billing" in gemini.HELP.lower()


def test_gemini_can_be_chosen_as_the_model_that_answers():
    number = str(list(MODELS).index("gemini") + 1)
    assert wizard.choose_models(FakeUI(answers=[number, ""])) == ["gemini"]


# ---- the key check (a server install) ----

def test_the_check_is_one_tiny_request_to_a_model_with_no_free_tier():
    http = FakeHttp((200, {"candidates": []}))
    result = gemini.check_key(KEY, http)
    assert result.status == "ok" and "billing" in result.message.lower()
    (sent,) = http.calls
    body = json.loads(sent["body"])
    assert sent["method"] == "POST"
    assert sent["url"] == f"https://generativelanguage.googleapis.com/v1beta/models/{gemini.CHECK_MODEL}:generateContent"
    assert gemini.CHECK_MODEL == TIER_MODELS["large"]           # the free tier does not offer it
    assert sent["headers"]["x-goog-api-key"] == KEY and KEY not in sent["url"]
    assert body["generationConfig"]["maxOutputTokens"] <= 32


@pytest.mark.parametrize("reply, status", [
    ((400, _error("INVALID_ARGUMENT", 400, "API key not valid.", "API_KEY_INVALID")), "invalid"),
    ((401, _error("UNAUTHENTICATED", 401)), "invalid"),
    ((403, _error("PERMISSION_DENIED", 403, "Your API key was reported as leaked.")), "invalid"),
    ((429, _error("RESOURCE_EXHAUSTED", 429,
                  "Quota exceeded for metric: generate_content_free_tier_requests, limit: 0")), "no_credit"),
    ((400, _error("FAILED_PRECONDITION", 400, "Billing is not enabled for this project.")), "no_credit"),
    ((402, _error("PAYMENT_REQUIRED", 402, "Prepay credit depleted.")), "no_credit"),
    ((429, _error("RESOURCE_EXHAUSTED", 429, "Rate limit exceeded, try again later.")), "unavailable"),
    ((503, _error("UNAVAILABLE", 503)), "unavailable"),
    ((500, b"<html>"), "unavailable"),
    (core.NetworkError("no route"), "unavailable"),
])
def test_the_check_tells_the_problems_apart(reply, status):
    result = gemini.check_key(KEY, FakeHttp(reply))
    assert result.status == status and result.message and KEY not in result.message


def test_an_unpaid_key_is_refused_with_what_to_do():
    reply = (429, _error("RESOURCE_EXHAUSTED", 429, "Quota exceeded ... free_tier ... limit: 0"))
    message = gemini.check_key(KEY, FakeHttp(reply)).message.lower()
    assert "billing" in message and ("free" in message or "unpaid" in message)


def test_a_key_without_prepaid_credit_is_told_where_to_buy_it():
    """What Google really answers to a new account on the prepay plan (2026-12-23)."""
    reply = (402, _error("RESOURCE_EXHAUSTED", 402, "Your prepayment credits are depleted. Please go to AI Studio"))
    check = gemini.check_key(KEY, FakeHttp(reply))
    assert check.status == "no_credit" and "aistudio.google.com/billing" in check.message


def test_the_check_does_not_use_a_model_closed_to_new_projects():
    assert gemini.CHECK_MODEL == "gemini-4-carbon"        # gemini-4-argon answers new projects with 404


def test_an_unpaid_key_is_never_stored():
    store = FakeStore()
    unpaid = (429, _error("RESOURCE_EXHAUSTED", 429, "free_tier limit: 0"))
    spec = core.SecretSpec(gemini.SECRET, gemini.HELP, check=lambda v: gemini.check_key(v, FakeHttp(unpaid)))
    with pytest.raises(core.Abort):
        core.collect_secret(FakeUI(secrets=[KEY], confirms=[False]), store, spec)
    assert not store.has(gemini.SECRET)


# ---- where the key is asked ----

def test_google_cloud_asks_no_gemini_key():
    assert "gemini" in GCP.KEYLESS_MODELS and "gemini" not in getattr(VPS, "KEYLESS_MODELS", ())
    names = [s.name for s in wizard.secret_specs(["gemini", "claude"], list(SOURCES.values()), FakeUI(), FakeHttp(),
                                                 keyless=GCP.KEYLESS_MODELS)]
    assert "gemini_api_key" not in names and names[0] == "anthropic_api_key"


def test_a_server_asks_the_gemini_key_first():
    names = [s.name for s in wizard.secret_specs(["gemini"], list(SOURCES.values()), FakeUI(), FakeHttp(),
                                                 polling=True)]
    assert names[0] == "gemini_api_key"


class Keyless:
    KEYLESS_MODELS = ("gemini",)

    def __init__(self):
        self.secrets = FakeStore()

    def llm_vendors(self):
        return ["gemini"]


def test_the_keys_step_of_google_cloud_does_not_wait_for_a_gemini_key():
    cloud = Keyless()
    steps = {s.name: s for s in wizard.build_steps(cloud, list(SOURCES.values()), FakeUI(), FakeHttp())}
    for name in ("garmin_personal_api_key", "telegram_bot_token", "telegram_chat_id", "telegram_webhook_secret"):
        cloud.secrets.put(name, "v")
    assert steps["keys"].done()


def test_a_server_install_with_gemini_writes_its_key(tmp_path):
    world = World()
    number = str(list(MODELS).index("gemini") + 1)
    ui = FakeUI(answers=[number, ""], secrets=["AIza-TYPED-1", "garmin-TYPED-2", "123456:TYPED-3-abcdef"],
                confirms=[True])
    server = run(world, tmp_path, ui)
    env = read_env(server.env.path)
    assert env["LLM_VENDORS"] == "gemini" and env["GEMINI_API_KEY"] == "AIza-TYPED-1"
    assert "ANTHROPIC_API_KEY" not in env and "AIza-TYPED-1" not in ui.text


# ---- Google Cloud: the project may call the models ----

@pytest.mark.parametrize("region, location", [
    ("europe-west3", "eu"), ("europe-north2", "eu"), ("us-central1", "us"), ("us-east5", "us"),
    ("asia-northeast1", "global"), ("northamerica-northeast1", "global"), ("me-central1", "global")])
def test_the_location_follows_the_region(region, location):
    assert gemini.vertex_location(region) == location


def _with(vendors):
    return TFVARS + f"llm_vendors    = {json.dumps(vendors)}\n"


def _base_shell():
    return _tf().on("auth print-access-token", out=TOKEN)


def test_with_gemini_the_base_step_checks_vertex_ai_once(tmp_path):
    http = FakeHttp((200, {"candidates": []}))
    ui = FakeUI(confirms=[True])
    _cloud(tmp_path, _base_shell(), ui, tfvars=_with(["gemini"]), http=http).prepare_base()
    (sent,) = http.calls
    assert sent["method"] == "POST" and sent["url"] == (
        "https://aiplatform.eu.rep.googleapis.com/v1/projects/my-project/locations/eu/"
        f"publishers/google/models/{TIER_MODELS['small']}:generateContent")
    assert sent["headers"]["Authorization"] == f"Bearer {TOKEN}"
    assert json.loads(sent["body"])["generationConfig"]["maxOutputTokens"] <= 32
    assert TOKEN not in ui.text and "Gemini" in ui.text


def test_the_global_location_has_its_own_address(tmp_path):
    http = FakeHttp((200, {"candidates": []}))
    tfvars = _with(["gemini"]).replace('"europe-west3"', '"asia-northeast1"')
    _cloud(tmp_path, _base_shell(), FakeUI(confirms=[True]), tfvars=tfvars, http=http).prepare_base()
    assert http.calls[0]["url"].startswith(
        "https://aiplatform.googleapis.com/v1/projects/my-project/locations/global/publishers/google/models/")


def test_a_service_switched_on_a_moment_ago_is_waited_for(tmp_path):
    http = FakeHttp((403, _error("PERMISSION_DENIED", 403, "Vertex AI API has not been used in project",
                                 "SERVICE_DISABLED")), (200, {"candidates": []}))
    _cloud(tmp_path, _base_shell(), FakeUI(confirms=[True]), tfvars=_with(["gemini"]), http=http).prepare_base()
    assert len(http.calls) == 2


@pytest.mark.parametrize("reply", [
    (404, _error("NOT_FOUND", 404, "Publisher Model was not found")),
    (403, _error("PERMISSION_DENIED", 403, "Permission denied on resource")),
    (400, _error("FAILED_PRECONDITION", 400, "Billing account is disabled"))])
def test_a_project_that_cannot_call_the_models_stops_with_a_reason(tmp_path, reply):
    http = FakeHttp(reply)
    with pytest.raises(core.Abort) as e:
        _cloud(tmp_path, _base_shell(), FakeUI(confirms=[True]), tfvars=_with(["gemini"]), http=http).prepare_base()
    assert "Gemini" in str(e.value) and TOKEN not in str(e.value) and KEY not in str(e.value)


def test_without_gemini_nothing_is_checked(tmp_path):
    shell = _tf()
    _cloud(tmp_path, shell, FakeUI(confirms=[True]), tfvars=TFVARS, http=FakeHttp()).prepare_base()
    assert not shell.ran("print-access-token")
