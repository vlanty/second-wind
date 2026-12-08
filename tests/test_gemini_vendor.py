"""Gemini as a vendor of the bot: settings, wiring, logs, Terraform, the server install, evals.
In Google Cloud it is reached through Vertex AI under the bot's service account (no key); on a server,
with a Gemini API key. An existing install does not change. Written before the code."""

import logging
import re
from pathlib import Path

import pytest

from secondwind.adapters.llm import make_llm
from secondwind.adapters.llm.gemini import GeminiLLM
from secondwind.apps import log_safety
from secondwind.apps.bot import handlers
from secondwind.apps.bot.config import BotConfig, ConfigError
from test_config import GOOD

REPO = Path(__file__).resolve().parent.parent
TF = REPO / "terraform"
# Made-up keys and tokens are put together at run time: a literal in Google's key shape in the code would be
# taken for a leaked key by secret scanners.
KEY = "AIza" + "SyD-VERY_SECRET-gemini-key-012345678"
KEY_SHAPED = "AIza" + "SyA" + "0123456789abcdefghijklmnopqrstuv"
TOKEN_SHAPED = "ya29" + ".a0AfB_byC-access-token-0123456789abcdefgh"
VPS = {"TELEGRAM_BOT_TOKEN": "123456:secret-token-value", "PLATFORM": "vps", "BOT_MODE": "polling",
       "DATABASE_URL": "postgresql://sw:pw@db:5432/secondwind", "TELEGRAM_CHAT_ID": "42", "OWNER_USER_ID": "u-1"}


# ---- factory and settings ----

def test_the_factory_makes_the_gemini_adapter():
    assert isinstance(make_llm("gemini"), GeminiLLM)


def test_the_bot_answers_with_gemini_when_it_is_first(monkeypatch):
    monkeypatch.setenv("LLM_VENDORS", "gemini,claude")
    handlers._llm.cache_clear()
    try:
        assert isinstance(handlers._llm(), GeminiLLM)
    finally:
        handlers._llm.cache_clear()


def test_on_a_server_gemini_needs_its_key():
    with pytest.raises(ConfigError) as e:
        BotConfig.from_env({**VPS, "LLM_VENDORS": "gemini"})
    assert "GEMINI_API_KEY" in str(e.value)
    config = BotConfig.from_env({**VPS, "LLM_VENDORS": "gemini", "GEMINI_API_KEY": KEY})
    assert config.llm_vendors == ["gemini"] and "VERY_SECRET" not in repr(config) + str(config)


def test_in_google_cloud_gemini_needs_its_location_not_a_key():
    with pytest.raises(ConfigError) as e:
        BotConfig.from_env({**GOOD, "LLM_VENDORS": "gemini"})
    assert "GEMINI_LOCATION" in str(e.value)
    for location in ("eu", "us", "global"):
        assert BotConfig.from_env({**GOOD, "LLM_VENDORS": "gemini", "GEMINI_LOCATION": location})


def test_an_unknown_location_stops_the_start():
    with pytest.raises(ConfigError) as e:
        BotConfig.from_env({**GOOD, "LLM_VENDORS": "gemini", "GEMINI_LOCATION": "europe-west3"})
    assert "GEMINI_LOCATION" in str(e.value)


def test_without_gemini_nothing_about_it_is_needed():
    assert BotConfig.from_env(GOOD).llm_vendors == ["claude"]
    assert BotConfig.from_env({**VPS, "LLM_VENDORS": "openai"}).llm_vendors == ["openai"]


def test_a_second_vendor_gemini_is_checked_too():
    """The second key is stored for switching later: a broken setting is found now, not then."""
    with pytest.raises(ConfigError):
        BotConfig.from_env({**VPS, "LLM_VENDORS": "claude,gemini"})


# ---- the key and Google's tokens never reach the logs ----

def test_the_gemini_key_is_redacted(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", KEY)
    assert "VERY_SECRET" not in log_safety.redact(f"bad key {KEY}")


@pytest.mark.parametrize("secret", [KEY, KEY_SHAPED, TOKEN_SHAPED])
def test_a_google_key_or_access_token_not_in_the_environment_is_redacted_too(monkeypatch, secret):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert secret not in log_safety.redact(f"403 for {secret}.")
    record = logging.LogRecord("x", logging.ERROR, "f", 1, "call failed: %s", (RuntimeError(secret),), None)
    log_safety.RedactSecrets().filter(record)
    assert secret not in record.getMessage()


def test_ordinary_words_are_not_taken_for_a_google_secret():
    line = "AIza ya29 gemini-3.8-flash location=eu route kind=model"
    assert log_safety.redact(line) == line


# ---- Terraform: nothing new unless Gemini is chosen ----

MAIN = (TF / "main.tf").read_text()
VARIABLES = (TF / "variables.tf").read_text()
CLOUD_RUN = (TF / "modules" / "cloud_run" / "main.tf").read_text()
CLOUD_RUN_VARS = (TF / "modules" / "cloud_run" / "variables.tf").read_text()
CHOSEN = r'contains\(var\.llm_vendors,\s*"gemini"\)'


def _resource(kind: str) -> list[str]:
    return re.findall(rf'^resource "{kind}" "\w+" {{\n.*?^}}', MAIN, re.M | re.S)


def test_terraform_accepts_gemini():
    body = re.search(r'^variable "llm_vendors" {\n(.*?)^}', VARIABLES, re.M | re.S).group(1)
    assert '"gemini"' in body and re.search(r'default\s*=\s*\["claude"\]', body)


def test_gemini_has_no_secret_in_google_cloud():
    secrets_map = re.search(r"llm_secrets\s*=\s*{(.*?)}", MAIN, re.S).group(1)
    assert "gemini" not in secrets_map and "gemini_api_key" not in MAIN
    core = re.search(r"core_secrets\s*=\s*(.*?)\n\n", MAIN, re.S).group(1)
    assert "keys(local.llm_secrets)" in core            # a vendor without a key adds no secret


def test_the_vertex_ai_service_is_switched_on_only_for_gemini():
    apis = _resource("google_project_service")[0]
    assert re.search(CHOSEN + r'\s*\?\s*\["aiplatform\.googleapis\.com"\]\s*:\s*\[\]', apis)
    assert apis.count("aiplatform.googleapis.com") == 1


def test_the_bot_may_only_call_models_and_only_with_gemini():
    (role,) = _resource("google_project_iam_custom_role")
    assert re.search(r'permissions\s*=\s*\["aiplatform\.endpoints\.predict"\]', role)
    assert re.search(r"count\s*=\s*" + CHOSEN + r"\s*\?\s*1\s*:\s*0", role)
    members = [m for m in _resource("google_project_iam_member") if "custom_role" in m or "gemini" in m]
    (member,) = members
    assert "google_service_account.bot.email" in member and re.search(r"count\s*=\s*" + CHOSEN, member)
    assert "roles/aiplatform.user" not in MAIN and "roles/aiplatform.admin" not in MAIN


def test_the_location_follows_the_region():
    local = re.search(r"gemini_location\s*=\s*(.*?)\n\s*\n", MAIN, re.S).group(1)
    assert re.search(r'startswith\(var\.gcp_region,\s*"europe-"\)\s*\?\s*"eu"', local)
    assert re.search(r'startswith\(var\.gcp_region,\s*"us-"\)\s*\?\s*"us"', local)
    assert '"global"' in local
    assert re.search(r"gemini_location\s*=\s*local\.gemini_location", MAIN)


def test_the_bot_gets_the_location_only_with_gemini():
    assert 'variable "gemini_location"' in CLOUD_RUN_VARS
    block = re.search(r'dynamic "env" {\s*for_each\s*=\s*' + CHOSEN + r'.*?\n      }', CLOUD_RUN, re.S)
    assert block and 'name  = "GEMINI_LOCATION"' in block.group(0)
    collector = CLOUD_RUN.split("# ── Bot Service")[0]
    assert "GEMINI" not in collector


def test_the_example_settings_name_gemini():
    assert "gemini" in (TF / "terraform.tfvars.example").read_text()


def test_the_package_is_pinned_for_the_bot_only():
    assert re.search(r"^google-genai==\d+\.\d+\.\d+$", (REPO / "requirements" / "bot.txt").read_text(), re.M)
    assert "google-genai" not in (REPO / "requirements" / "collector.txt").read_text()


# ---- the server install ----

def test_the_server_settings_have_a_place_for_the_key():
    example = (REPO / "deploy" / "vps" / ".env.example").read_text()
    assert re.search(r"^GEMINI_API_KEY=$", example, re.M) and "gemini" in example


def test_the_helper_can_replace_the_gemini_key():
    keys = re.search(r'^KEYS="([^"]*)"', (REPO / "deploy" / "vps" / "second-wind").read_text(), re.M).group(1)
    assert "gemini_api_key" in keys.split()


# ---- documentation ----

DOCS = REPO / "docs"


@pytest.mark.parametrize("page", ["gemini-key.md", "ru/gemini-key.md"])
def test_the_key_guide_warns_about_unpaid_keys_and_billing(page):
    text = (DOCS / page).read_text(encoding="utf-8").lower()
    assert "aistudio.google.com" in text and ("billing" in text or "биллинг" in text)
    assert "google cloud" in text                     # there no key is needed


@pytest.mark.parametrize("page", ["setup.md", "ru/setup.md", "install-vps.md", "ru/install-vps.md",
                                  "install-gcp.md", "ru/install-gcp.md"])
def test_the_install_pages_name_gemini(page):
    text = (DOCS / page).read_text(encoding="utf-8")
    assert "Gemini" in text and "gemini-key.md" in text


@pytest.mark.parametrize("page", ["setup.md", "ru/setup.md"])
def test_the_terms_of_google_are_stated(page):
    """No clinical use, no users under 18: Google's terms for its models; and billing must stay on."""
    text = (DOCS / page).read_text(encoding="utf-8")
    assert "18" in text and "service-terms" in text


# ---- measuring quality ----

def test_gemini_is_never_measured_on_real_data_by_accident(monkeypatch):
    import eval_tools
    monkeypatch.setenv("LLM_VENDORS", "gemini")
    assert eval_tools.use_synthetic([]) is True
