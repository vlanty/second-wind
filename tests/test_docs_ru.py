"""The documentation in Russian (docs/ru/) for the Russian site. Written before the translation.

A test cannot tell whether a translation says the same thing, but it can catch one that fell
behind: the same sections, the same commands in the code blocks, and anchors that exist."""

import re
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parent.parent / "docs"
PAGES = ["setup", "install-gcp", "second-model", "install-vps", "telegram-bot", "claude-key", "openai-key", "gemini-key", "garmin-key",
         "get-a-server", "commands", "how-vita-answers", "how-it-works", "operations"]


def _strip_code(text: str) -> str:
    return re.sub(r"```.*?```", "", text, flags=re.S)


def _headings(text: str) -> list[str]:
    return re.findall(r"^(#{1,4}) ", _strip_code(text), flags=re.M)


def _code(text: str) -> list[str]:
    return re.findall(r"```.*?```", text, flags=re.S)


def slug(heading: str) -> str:
    """GitHub's (and Astro's) heading ids: lower case, punctuation dropped, spaces to hyphens."""
    s = heading.strip().lower()
    s = re.sub(r"[^\w\- ]", "", s)
    return s.replace(" ", "-")


def _anchors(text: str) -> set[str]:
    return {slug(h) for h in re.findall(r"^#{1,4} (.+)$", _strip_code(text), flags=re.M)}


@pytest.mark.parametrize("page", PAGES)
def test_every_page_has_a_russian_version_with_the_same_shape(page):
    en = (DOCS / f"{page}.md").read_text(encoding="utf-8")
    ru = (DOCS / "ru" / f"{page}.md").read_text(encoding="utf-8")
    assert _headings(ru) == _headings(en), page
    assert _code(ru) == _code(en), page                       # commands stay exactly the same
    assert re.search(r"[а-яё]", _strip_code(ru), flags=re.I), page


@pytest.mark.parametrize("page", PAGES)
def test_links_between_russian_pages_point_to_existing_sections(page):
    ru = (DOCS / "ru" / f"{page}.md").read_text(encoding="utf-8")
    for target, anchor in re.findall(r"\]\((?:([\w-]+)\.md)?#([^)]+)\)", ru):
        other = (DOCS / "ru" / f"{target or page}.md").read_text(encoding="utf-8")
        assert anchor in _anchors(other), (page, target, anchor)
    for target in re.findall(r"\]\(([\w-]+)\.md[)#]", ru):
        assert (DOCS / "ru" / f"{target}.md").exists() or target == "methods", (page, target)
