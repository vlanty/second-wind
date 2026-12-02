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
    assert re.search(r"^#{2,3} .*Windows", page(lang), re.M)


# ── a Mac is a supported server, not an aside ────────────────────────────────
@pytest.mark.parametrize("lang", LANGS)
def test_a_mac_has_a_section_of_its_own(lang):
    text = page(lang)
    assert re.search(r"^### .*Mac", text, re.M)
    for part in ("Homebrew", "Colima", "brew services start colima", "Docker Desktop"):
        assert part in text, (lang, part)




@pytest.mark.parametrize("lang", LANGS)
def test_the_server_page_names_a_mac_and_links_the_section(lang):
    text = (DOCS / f"{lang}get-a-server.md").read_text(encoding="utf-8")
    anchor = "#mac" if lang else "#a-mac"                             # the heading is "Mac" in Russian
    assert "Mac" in text and f"install-vps.md{anchor}" in text


# ── written for someone who is not technical ─────────────────────────────────
JARGON = ("Docker", "SSH", "VPS", "WSL", "Colima", "Homebrew", "sudo", "curl", "container", "контейнер")


def slug(heading: str) -> str:
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def sections(text: str, level: str) -> dict[str, str]:
    """The body of every heading of this level, by its heading."""
    parts = re.split(rf"^{level} (.+)$", text, flags=re.M)
    return {parts[i]: parts[i + 1] for i in range(1, len(parts), 2)}


@pytest.mark.parametrize("lang", LANGS)
def test_the_first_screen_uses_no_jargon(lang):
    first = page(lang).split("\n## ")[0]
    assert not [w for w in JARGON if w in first], (lang, [w for w in JARGON if w in first])


@pytest.mark.parametrize("lang", LANGS)
def test_the_first_choice_is_which_computer_and_every_answer_leads_somewhere(lang):
    text = page(lang)
    h2 = list(sections(text, "##"))
    table = sections(text, "##")[h2[0]]
    anchors = re.findall(r"\]\(#([^)]+)\)", table)
    assert len(anchors) >= 4
    headings = {slug(h) for h in re.findall(r"^#{2,4} (.+)$", text, re.M)}
    assert set(anchors) <= headings, (lang, set(anchors) - headings)
    for way in ("Mac", "Windows", "Linux"):
        assert way in table, (lang, way)


@pytest.mark.parametrize("lang", LANGS)
def test_each_way_to_get_a_terminal_has_numbered_steps(lang):
    steps = sections(page(lang), "###")
    ways = {h: b for h, b in steps.items() if re.search(r"Mac|Windows|Linux|server|сервер", h)}
    assert len(ways) == 4, (lang, list(steps))
    for heading, body in ways.items():
        assert len(re.findall(r"^\d+\. ", body, re.M)) >= 2, (lang, heading)


@pytest.mark.parametrize("lang", LANGS)
def test_a_terminal_is_explained_with_how_to_paste_into_it(lang):
    text = page(lang)
    assert re.search(r"^### .*(terminal|терминал)", text, re.M | re.I)
    for keys in ("Cmd+V", "Ctrl+Shift+V"):
        assert keys in text, (lang, keys)


@pytest.mark.parametrize("lang", LANGS)
def test_a_windows_pc_is_told_that_easier_ways_exist(lang):
    body = next(b for h, b in sections(page(lang), "###").items() if "Windows" in h)
    assert "(install-gcp.md)" in body or "install-gcp.md" in body


@pytest.mark.parametrize("lang", LANGS)
def test_the_page_says_what_the_person_will_see(lang):
    text = page(lang)
    assert "Second Wind is running" in text
    assert text.count("|") > 30                                      # the questions are a table, not a story


def test_the_installer_sends_a_windows_user_to_the_windows_steps(tmp_path):
    script = (ROOT / "deploy" / "vps" / "install.sh").read_text()
    assert 'docs/install-vps.md"' in script and "$GUIDE#a-windows-pc" in script
