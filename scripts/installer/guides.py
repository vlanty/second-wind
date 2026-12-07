"""Step-by-step pages that are the same for every install: how to create the Telegram bot, where to get
each key, how to get a server. The installer shows the link next to the question that needs it.

The pages are in the repository (docs/ and docs/ru/); GitHub shows them whatever happens to the project site.
"""

from __future__ import annotations

BASE = "https://github.com/vlanty/second-wind/blob/main/docs"

GUIDES = ("telegram-bot", "claude-key", "openai-key", "gemini-key", "garmin-key", "get-a-server")


def link(name: str, lang: str = "en") -> str:
    """The address of a page, in English or in Russian; a name that is not a guide is a mistake."""
    if name not in GUIDES:
        raise KeyError(f"no such guide: {name}")
    return f"{BASE}/{'ru/' if lang == 'ru' else ''}{name}.md"


def lines(name: str) -> str:
    """What the person sees under a question."""
    return f"Step by step: {link(name)}\nПо-русски: {link(name, 'ru')}"
