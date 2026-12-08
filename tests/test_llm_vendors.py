"""Choosing the AI vendor at deploy time: settings, wiring, secrets, logs, Terraform, evals.
Claude stays the default and an existing install does not change. Written before the code."""

import logging
import re
from datetime import date
from pathlib import Path

import pytest

from secondwind.adapters.llm import VENDORS, make_llm
from secondwind.adapters.llm.claude import ClaudeLLM
from secondwind.apps import log_safety
from secondwind.apps.bot import handlers
from secondwind.apps.bot.config import BotConfig, ConfigError
from secondwind.core import tools
from test_config import GOOD

REPO = Path(__file__).resolve().parent.parent
TF = REPO / "terraform"
KEY = "sk-proj-VERY_SECRET-openai-key-0123456789"


def _openai_class():
    from secondwind.adapters.llm.openai import OpenAILLM
    return OpenAILLM


# ---- factory and settings ----

def test_the_factory_knows_the_vendors_and_defaults_to_claude():
    assert VENDORS == ("claude", "openai", "gemini")
    assert isinstance(make_llm(), ClaudeLLM) and isinstance(make_llm("openai"), _openai_class())
    with pytest.raises(ValueError):
        make_llm("other")


def test_claude_is_the_default_setting():
    assert BotConfig.from_env(GOOD).llm_vendors == ["claude"]
    assert BotConfig.from_env({**GOOD, "LLM_VENDORS": ""}).llm_vendors == ["claude"]


def test_the_vendors_are_an_ordered_list():
    assert BotConfig.from_env({**GOOD, "LLM_VENDORS": "openai, claude"}).llm_vendors == ["openai", "claude"]


@pytest.mark.parametrize("value", ["mistral", "claude,claude", "OpenAI"])
def test_a_bad_vendor_list_stops_the_start(value):
    with pytest.raises(ConfigError) as e:
        BotConfig.from_env({**GOOD, "LLM_VENDORS": value})
    assert "LLM_VENDORS" in str(e.value)


@pytest.mark.parametrize("setting, openai", [(None, False), ("openai", True), ("openai,claude", True),
                                             ("claude,openai", False)])
def test_the_bot_answers_with_the_first_vendor(monkeypatch, setting, openai):
    monkeypatch.delenv("LLM_VENDORS", raising=False)
    if setting:
        monkeypatch.setenv("LLM_VENDORS", setting)
    handlers._llm.cache_clear()
    try:
        assert isinstance(handlers._llm(), _openai_class() if openai else ClaudeLLM)
    finally:
        handlers._llm.cache_clear()


def test_the_log_lines_name_no_vendor():
    text = (REPO / "secondwind" / "apps" / "bot" / "handlers.py").read_text()
    assert not re.search(r'logger\.\w+\("[^"]*(Claude|OpenAI|Gemini)', text)


# ---- the key never reaches the logs ----

def test_the_openai_key_is_redacted(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", KEY)
    assert "VERY_SECRET" not in log_safety.redact(f"bad key {KEY}")


@pytest.mark.parametrize("key", [KEY, "sk-svcacct-abcdefghij0123456789XYZ", "sk-abcdefghij0123456789abcdefghij"])
def test_a_key_that_is_not_in_the_environment_is_redacted_too(monkeypatch, key):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert key not in log_safety.redact(f"401 for {key}.")
    record = logging.LogRecord("x", logging.ERROR, "f", 1, "call failed: %s", (RuntimeError(key),), None)
    log_safety.RedactSecrets().filter(record)
    assert key not in record.getMessage()


def test_ordinary_words_are_not_taken_for_a_key():
    line = "task-sk-1 risk-free desk-based route kind=model"
    assert log_safety.redact(line) == line


# ---- Terraform ----

MAIN = (TF / "main.tf").read_text()
VARIABLES = (TF / "variables.tf").read_text()
CLOUD_RUN = (TF / "modules" / "cloud_run" / "main.tf").read_text()


def _variable(name: str) -> str:
    found = re.search(rf'^variable "{name}" {{\n(.*?)^}}', VARIABLES, re.M | re.S)
    assert found, f"no variable {name}"
    return found.group(1)


def test_terraform_defaults_to_claude_and_checks_the_list():
    body = _variable("llm_vendors")
    assert re.search(r'default\s*=\s*\["claude"\]', body) and "list(string)" in body
    assert "validation" in body and '"openai"' in body and "length(var.llm_vendors) > 0" in body


def test_only_the_chosen_vendors_keys_exist():
    assert re.search(r'claude\s*=\s*"anthropic_api_key"', MAIN)
    assert re.search(r'openai\s*=\s*"openai_api_key"', MAIN)
    core = re.search(r"core_secrets\s*=\s*(.*?)\n\n", MAIN, re.S).group(1)
    assert "var.llm_vendors" in core and '"anthropic_api_key"' not in core
    for name in ("telegram_bot_token", "telegram_chat_id", "telegram_webhook_secret"):
        assert name in core


def test_the_setting_reaches_the_bot_only_when_it_is_not_the_default():
    assert re.search(r"llm_vendors\s*=\s*var\.llm_vendors", MAIN)
    assert 'name  = "LLM_VENDORS"' in CLOUD_RUN
    assert re.search(r'var\.llm_vendors\s*==\s*tolist\(\["claude"\]\)\s*\?\s*\[\]', CLOUD_RUN)
    collector = CLOUD_RUN.split("# ── Bot Service")[0]
    assert "llm_vendors" not in collector


def test_the_example_settings_show_the_option():
    assert "llm_vendors" in (TF / "terraform.tfvars.example").read_text()


def test_the_openai_package_is_pinned_for_the_bot_only():
    assert re.search(r"^openai==\d+\.\d+\.\d+$", (REPO / "requirements" / "bot.txt").read_text(), re.M)
    assert "openai" not in (REPO / "requirements" / "collector.txt").read_text()


# ---- measuring quality ----

@pytest.mark.parametrize("script", ["eval_scope.py", "eval_tools.py"])
def test_the_evals_use_the_chosen_vendor(script):
    text = (REPO / "scripts" / script).read_text()
    assert "make_llm" in text and "ClaudeLLM" not in text and "LLM_VENDORS" in text


def test_the_made_up_data_needs_no_cloud_and_feeds_the_answer(monkeypatch):
    import eval_tools
    for name in ("GCP_PROJECT", "BQ_DATASET", "OWNER_USER_ID"):
        monkeypatch.delenv(name, raising=False)
    today = date(2026, 11, 28)
    reader = eval_tools.make_reader(synthetic=True, today=today)
    context = handlers._context(reader)
    for part in ("LAST WORKOUT", "HEALTH BY DAY", "PERSONAL RECORDS"):
        assert part in context
    assert "unavailable" not in context
    for tool in tools.for_reader(reader, today):
        args = {"start": "2026-10-01", "end": "2026-10-31"}
        if tool.name == "workouts":
            args |= {"sport": "all", "sort": "date", "limit": 20}
        if tool.name == "sport_stats":
            args |= {"min_minutes": 2}
        out = tool.run(args)
        assert out and out != "no rows", tool.name


def test_openai_is_never_measured_on_real_data_by_accident(monkeypatch):
    import eval_tools
    monkeypatch.setenv("LLM_VENDORS", "openai")
    assert eval_tools.use_synthetic([]) is True
    assert eval_tools.use_synthetic(["--real-data"]) is False
    monkeypatch.delenv("LLM_VENDORS")
    assert eval_tools.use_synthetic([]) is False and eval_tools.use_synthetic(["--synthetic"]) is True


def test_the_collector_masks_the_garmin_key_in_its_log(monkeypatch, caplog):
    import logging

    from secondwind.apps.collector import main as collector   # noqa: F401  (installs the filter)
    key = "garmin-personal-key-0123456789"
    monkeypatch.setenv("GARMIN_PERSONAL_API_KEY", key)
    record = logging.LogRecord("collector", logging.ERROR, __file__, 1, "garmin failed: %s", (f"401 for {key}",), None)
    log_safety.RedactSecrets().filter(record)
    assert key not in record.getMessage()
    assert any(log_safety._FILTER in h.filters for h in logging.getLogger().handlers)
