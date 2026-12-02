"""The instruction for a server install, written for someone who sees it for the first time.
Written before the instruction."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
COMMAND = "curl -fsSL https://raw.githubusercontent.com/vlanty/second-wind/main/deploy/vps/install.sh | sh"
GUIDES = ("get-a-server", "telegram-bot", "claude-key", "openai-key", "garmin-key")
LANGS = ["", "ru/"]


def page(lang: str) -> str:
    return (DOCS / f"{lang}install-vps.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("lang", LANGS)
def test_it_is_a_real_instruction_not_a_plan(lang):
    text = page(lang)
    assert "🚧" not in text and "in development" not in text.lower() and "в разработке" not in text.lower()
    assert len(text) > 4000


@pytest.mark.parametrize("lang", LANGS)
def test_the_whole_installation_is_one_command_and_it_is_the_same_in_both_languages(lang):
    assert f"```bash\n{COMMAND}\n```" in page(lang)


@pytest.mark.parametrize("lang", LANGS)
def test_it_links_the_guides_it_needs(lang):
    text = page(lang)
    for name in GUIDES:
        assert f"({name}.md" in text, (lang, name)


@pytest.mark.parametrize("lang", LANGS)
def test_windows_goes_through_wsl_with_the_commands_to_set_it_up(lang):
    text = page(lang)
    assert "WSL" in text and "wsl --install" in text


@pytest.mark.parametrize("lang", LANGS)
def test_it_covers_the_everyday_things(lang):
    text = page(lang)
    for part in ("/backup", "/status", "second-wind uninstall", "second-wind update", "second-wind key", "second-wind logs"):
        assert part in text, (lang, part)


def test_it_warns_that_a_bot_already_working_elsewhere_must_not_be_reused():
    text = page("")
    assert re.search(r"already (works|runs|answers)", text) and "new bot" in text.lower()


def test_it_says_where_the_keys_are_kept_and_that_the_cloud_install_differs():
    text = page("")
    assert ".env" in text and "chmod" not in text.split("## ")[0]          # no shell archaeology in the intro
    assert "[Install in Google Cloud](install-gcp.md)" in text


@pytest.mark.parametrize("lang", LANGS)
def test_the_everywhere_pages_no_longer_say_a_server_is_in_development(lang):
    setup = (DOCS / f"{lang}setup.md").read_text(encoding="utf-8")
    row = next(l for l in setup.splitlines() if "install-vps.md" in l)
    assert "🚧" not in row and "✅" in row
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "🚧" not in next(l for l in readme.splitlines() if "install-vps.md" in l)


def test_the_site_does_not_badge_the_server_page_as_unfinished():
    sync = (ROOT / "site" / "scripts" / "sync-content.mjs").read_text(encoding="utf-8")
    badges = re.search(r"const DOC_BADGES = \{(.*?)\};", sync, re.S).group(1)
    assert "install-vps" not in badges


@pytest.mark.parametrize("lang", LANGS)
def test_there_is_a_windows_section_the_installer_can_link_to(lang):
    assert re.search(r"^## .*Windows", page(lang), re.M)


# ── a Mac is a supported server, not an aside ────────────────────────────────
@pytest.mark.parametrize("lang", LANGS)
def test_a_mac_has_a_section_of_its_own(lang):
    text = page(lang)
    assert re.search(r"^## macOS", text, re.M)
    for part in ("Homebrew", "Colima", "brew services start colima", "Docker Desktop"):
        assert part in text, (lang, part)


@pytest.mark.parametrize("lang", LANGS)
def test_the_page_says_up_front_that_a_mac_will_do(lang):
    intro = page(lang).split("## ")[0]
    assert "Mac" in intro


@pytest.mark.parametrize("lang", LANGS)
def test_the_server_page_names_a_mac_and_links_the_section(lang):
    text = (DOCS / f"{lang}get-a-server.md").read_text(encoding="utf-8")
    assert "Mac" in text and "install-vps.md#macos" in text
