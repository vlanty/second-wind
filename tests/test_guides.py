"""Step-by-step pages that are the same for every install (the Telegram bot, the AI model keys, the
Garmin key, getting a server), and the installer pointing to them at each question. Written before the code."""

import re
from pathlib import Path

import pytest

from installer import core, guides, wizard
from installer.sources import SOURCES, garmin
from installer_fakes import FakeHttp, FakeStore, FakeUI

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
NAMES = ["telegram-bot", "claude-key", "openai-key", "gemini-key", "garmin-key", "get-a-server"]
BASE = "https://github.com/vlanty/second-wind/blob/main/docs"


# ── the links ────────────────────────────────────────────────────────────────
def test_the_guides_are_these():
    assert sorted(guides.GUIDES) == sorted(NAMES)


@pytest.mark.parametrize("name", NAMES)
def test_a_link_points_to_the_page_in_the_language(name):
    assert guides.link(name) == f"{BASE}/{name}.md"
    assert guides.link(name, "ru") == f"{BASE}/ru/{name}.md"


def test_an_unknown_guide_is_a_mistake_not_a_dead_link():
    with pytest.raises(KeyError):
        guides.link("no-such-page")


def test_the_lines_the_person_sees_carry_both_languages():
    lines = guides.lines("claude-key")
    assert guides.link("claude-key") in lines and guides.link("claude-key", "ru") in lines
    assert "\n" in lines and lines.startswith("Step by step")


# ── every guide is a real page, in both languages ────────────────────────────
@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("lang", ["", "ru/"])
def test_the_page_exists_and_has_a_title(name, lang):
    text = (DOCS / f"{lang}{name}.md").read_text(encoding="utf-8")
    assert text.startswith("# ") and len(text) > 600


@pytest.mark.parametrize("name", NAMES)
def test_the_russian_page_is_in_russian(name):
    text = (DOCS / "ru" / f"{name}.md").read_text(encoding="utf-8")
    assert len(re.findall(r"[а-яё]", re.sub(r"```.*?```", "", text, flags=re.S), flags=re.I)) > 200


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("lang", ["", "ru/"])
def test_relative_links_in_a_guide_reach_existing_pages(name, lang):
    text = (DOCS / f"{lang}{name}.md").read_text(encoding="utf-8")
    for target in re.findall(r"\]\((?!https?:|#)([^)#]+)", text):
        assert (DOCS / lang / target).resolve().exists(), (name, lang, target)


def test_the_pages_are_in_the_russian_checks_and_on_the_site():
    ru_test = (ROOT / "tests" / "test_docs_ru.py").read_text(encoding="utf-8")
    sync = (ROOT / "site" / "scripts" / "sync-content.mjs").read_text(encoding="utf-8")
    on_site = re.search(r"const DOCS = \[(.*?)\];", sync, re.S).group(1)
    for name in NAMES:
        assert f'"{name}"' in ru_test, name         # the same sections and commands in both languages
        assert f'"{name}"' in on_site, name


# ── what each page has to tell ───────────────────────────────────────────────
MUST = {
    "telegram-bot": ["t.me/BotFather", "/newbot", "/revoke", "username"],
    "claude-key": ["console.anthropic.com", "credit", "limit", "sk-ant-"],
    "openai-key": ["platform.openai.com", "credit", "limit", "sk-"],
    "gemini-key": ["aistudio.google.com", "console.cloud.google.com/billing", "Vertex AI", "second-wind key"],
    "garmin-key": ["connect.garmin.com/app/settings/personalApiToken", "30", "90", "180", "once"],
    "get-a-server": ["Ubuntu", "2 GB", "SSH"],
}


@pytest.mark.parametrize("name", NAMES)
def test_each_english_page_says_what_a_person_needs(name):
    text = (DOCS / f"{name}.md").read_text(encoding="utf-8")
    for part in MUST[name]:
        assert part in text, (name, part)


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("lang", ["", "ru/"])
def test_the_address_of_the_service_is_the_same_in_both_languages(name, lang):
    text = (DOCS / f"{lang}{name}.md").read_text(encoding="utf-8")
    for part in MUST[name]:
        if "." in part or part.startswith("/") or part.startswith("sk-"):
            assert part in text, (name, lang, part)


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("lang", ["", "ru/"])
def test_no_page_holds_a_real_looking_secret(name, lang):
    text = (DOCS / f"{lang}{name}.md").read_text(encoding="utf-8")
    assert not re.search(r"sk-ant-[A-Za-z0-9_-]{20,}", text)
    assert not re.search(r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9_-]{30,}", text)
    assert not re.search(r"\d{6,}:[A-Za-z0-9_-]{30,}", text)


@pytest.mark.parametrize("lang", ["", "ru/"])
def test_the_server_page_recommends_no_company(lang):
    text = (DOCS / f"{lang}get-a-server.md").read_text(encoding="utf-8").lower()
    for company in ("hetzner", "digitalocean", "digital ocean", "vultr", "linode", "contabo", "scaleway", "ovh",
                    "timeweb", "selectel", "amazon", "aws", "google cloud", "azure"):
        assert not re.search(rf"\b{re.escape(company)}\b", text), company


# ── the install guides point to the pages instead of repeating them ──────────
@pytest.mark.parametrize("lang", ["", "ru/"])
def test_the_google_cloud_guide_links_instead_of_repeating(lang):
    text = (DOCS / f"{lang}install-gcp.md").read_text(encoding="utf-8")
    for name in ("telegram-bot", "claude-key", "garmin-key"):
        assert f"({name}.md" in text, (lang, name)
    assert "/newbot" not in text and "console.anthropic.com" not in text and "personalApiToken" not in text


@pytest.mark.parametrize("lang", ["", "ru/"])
def test_the_setup_page_links_each_key_page(lang):
    text = (DOCS / f"{lang}setup.md").read_text(encoding="utf-8")
    for name in ("telegram-bot", "claude-key", "openai-key", "gemini-key", "garmin-key"):
        assert f"({name}.md" in text, (lang, name)


# ── the installer shows the link at each question ────────────────────────────
class Store(FakeStore):
    pass


def test_a_question_shows_its_help_then_the_link():
    ui, store = FakeUI(secrets=["the-key"]), Store()
    spec = core.SecretSpec("anthropic_api_key", "HELP TEXT", check=lambda v: core.Check("ok"), guide="claude-key")
    core.collect_secret(ui, store, spec)
    text = ui.text
    assert text.index("HELP TEXT") < text.index(guides.link("claude-key")) < text.index(guides.link("claude-key", "ru"))
    assert store.values["anthropic_api_key"] == "the-key"


def test_a_question_without_a_guide_shows_no_link():
    ui = FakeUI(secrets=["v"])
    core.collect_secret(ui, Store(), core.SecretSpec("something", "HELP"))
    assert "github.com" not in ui.text


def test_a_value_that_is_already_stored_is_not_explained_again():
    ui = FakeUI()
    core.collect_secret(ui, Store(anthropic_api_key="x"), core.SecretSpec("anthropic_api_key", "HELP", guide="claude-key"))
    assert "github.com" not in ui.text


def test_the_guide_of_a_spec_must_exist():
    with pytest.raises(KeyError):
        core.collect_secret(FakeUI(secrets=["v"]), Store(), core.SecretSpec("x", "H", guide="no-such-page"))


GUIDE_FOR = {"telegram_bot_token": "telegram-bot", "telegram_chat_id": "telegram-bot",
             "anthropic_api_key": "claude-key", "openai_api_key": "openai-key", "gemini_api_key": "gemini-key",
             "garmin_personal_api_key": "garmin-key"}


def test_every_question_a_person_answers_has_a_guide_and_generated_ones_have_none():
    specs = wizard.secret_specs(["claude", "openai", "gemini"], list(SOURCES.values()), FakeUI(), FakeHttp())
    by_name = {s.name: s for s in specs}
    assert set(GUIDE_FOR) <= set(by_name)
    for name, guide in GUIDE_FOR.items():
        assert by_name[name].guide == guide, name
    for spec in specs:
        if spec.generate:
            assert spec.guide == "", spec.name


def test_the_modules_name_their_guide():
    from installer import telegram
    from installer.models import MODELS
    assert MODELS["claude"].GUIDE == "claude-key" and MODELS["openai"].GUIDE == "openai-key"
    assert garmin.GUIDE == "garmin-key" and telegram.GUIDE == "telegram-bot"
    for module in [*MODELS.values(), *SOURCES.values(), telegram]:
        assert module.GUIDE in guides.GUIDES
