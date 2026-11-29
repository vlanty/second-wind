"""Knowledge base: articles in kb/<lang>/*.md of the project repository.

The source of truth is the project repository and the project site built from it. A deployment
carries only what the bot shows in the chat (title and summary from the front matter) and always
links to the canonical site; nothing is fetched at runtime. The bot shows only articles a person
has reviewed (`reviewed:` date in the front matter).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

KB_DIR = Path(__file__).resolve().parent.parent.parent / "kb"
# The canonical places, on purpose not configurable per deployment.
SITE = "https://secondwind.vlant.me"
REPO = "https://github.com/vlanty/second-wind"
LANGS = ("ru", "en")


@dataclass(frozen=True)
class Article:
    id: str
    lang: str
    title: str
    summary: str
    keywords: tuple[str, ...]
    sources: tuple[str, ...]
    body: str
    reviewed: str | None
    bot_metric: str | None


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().replace("ё", "е")).strip()


@lru_cache(maxsize=4)
def _load(lang: str, folder: str = "") -> dict[str, Article]:
    out = {}
    for path in sorted((KB_DIR / lang / folder).glob("*.md")):
        _, front, body = path.read_text(encoding="utf-8").split("---", 2)
        m = yaml.safe_load(front)
        reviewed = m.get("reviewed")
        out[m["id"]] = Article(m["id"], lang, m["title"], m["summary"], tuple(m.get("keywords") or ()),
                               tuple(m.get("sources") or ()), body.strip(),
                               str(reviewed) if reviewed else None, m.get("bot_metric"))
    return out


def articles(lang: str, reviewed_only: bool = True) -> dict[str, Article]:
    all_ = _load(lang if lang in LANGS else "en")
    return {k: a for k, a in all_.items() if a.reviewed or not reviewed_only}


def find(text: str, lang: str) -> Article | None:
    """The reviewed article whose keywords the question mentions most (longer keywords first)."""
    q = _norm(text)
    best, score = None, 0
    for a in articles(lang).values():
        hits = sum(len(k) for k in a.keywords if _norm(k) in q)
        if hits > score:
            best, score = a, hits
    return best


def methods(lang: str) -> dict[str, Article]:
    """How the bot calculates its estimates, one article per method (kb/<lang>/methods/)."""
    return _load(lang if lang in LANGS else "en", "methods")


def methods_text(lang: str, method_id: str | None = None) -> str:
    """The text of one method, or of all of them (the tests check the numbers against the code)."""
    ms = methods(lang)
    return "\n".join(f"# {m.title}\n{m.body}" for k, m in ms.items() if method_id in (None, k))


def method_url(method_id: str, lang: str) -> str:
    return f"{SITE}/{'' if lang == 'en' else lang + '/'}methods/{method_id}/"


def url(article_id: str, lang: str) -> str:
    return f"{SITE}/{'' if lang == 'en' else lang + '/'}articles/{article_id}/"


def source_url(article_id: str, lang: str) -> str:
    return f"{REPO}/blob/main/kb/{lang}/{article_id}.md"
