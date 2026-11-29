"""Knowledge base: the full articles live in this repository (kb/) and on the project site; a
deployment shows only the summaries and always links to the canonical site. Written before the code."""

import re
from datetime import date

import pytest

from secondwind.apps.bot import handlers
from secondwind.core import kb
from secondwind.core.i18n import t
from secondwind.core.router import route

ALL = {lang: kb.articles(lang, reviewed_only=False) for lang in ("ru", "en")}


def test_every_article_exists_in_both_languages_with_a_summary_and_sources():
    assert set(ALL["ru"]) == set(ALL["en"]) and len(ALL["ru"]) >= 12
    for lang, arts in ALL.items():
        for a in arts.values():
            assert a.title and a.summary and a.sources and a.keywords and a.body, (lang, a.id)
            assert len(a.summary) <= 400, (lang, a.id)
            assert "(а)" not in a.body + a.summary, (lang, a.id)                   # neutral forms in Russian


def test_links_always_go_to_the_canonical_site(monkeypatch):
    monkeypatch.setenv("KB_SITE", "https://example.org")                      # a deployment cannot redirect them
    assert kb.url("hrv", "ru") == "https://secondwind.vlant.me/ru/articles/hrv/"
    assert kb.url("hrv", "en") == "https://secondwind.vlant.me/articles/hrv/"
    assert kb.source_url("hrv", "ru") == "https://github.com/vlanty/second-wind/blob/main/kb/ru/hrv.md"


def test_only_reviewed_articles_reach_the_bot(monkeypatch):
    monkeypatch.setattr(kb, "articles", lambda lang, reviewed_only=True: {} if reviewed_only else ALL[lang])
    assert route("что такое hrv", "ru", date(2026, 11, 29)).key == "model"


@pytest.fixture
def reviewed(monkeypatch):
    def fake(lang, reviewed_only=True):
        return ALL[lang]
    monkeypatch.setattr(kb, "articles", fake)


@pytest.mark.parametrize("text,lang,aid", [
    ("что такое hrv?", "ru", "hrv"), ("Что такое VO2 max", "ru", "vo2max"), ("зачем бегать медленно", "ru", "easy-running"),
    ("что значит body battery", "ru", "body-battery-stress"), ("объясни что такое лактатный порог", "ru", "zones"),
    ("what is hrv", "en", "hrv"), ("what is a taper", "en", "taper"), ("what is acwr", "en", "load"),
])
def test_explain_questions_find_the_article(reviewed, text, lang, aid):
    r = route(text, lang, date(2026, 11, 29))
    assert (r.key, r.params.get("id")) == ("kb.explain", aid), r


@pytest.mark.parametrize("text", ["почему у меня низкий hrv", "что такое счастье", "what is the capital of France",
                                  "какой у меня hrv сегодня", "что такое hrv и почему у меня он низкий",
                                  "what is my hrv today"])
def test_other_questions_do_not(reviewed, text):
    assert route(text, "ru", date(2026, 11, 29)).key != "kb.explain"


def test_the_bot_shows_the_summary_and_a_link_not_the_article(reviewed, monkeypatch):
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    monkeypatch.setenv("OWNER_USER_ID", "u-1")
    monkeypatch.setattr(handlers, "_bq", lambda update: None)
    upd = type("U", (), {"effective_chat": type("C", (), {"id": 42})()})()
    text, kw = handlers._fast_answer(upd, route("что такое hrv", "ru", date(2026, 11, 29)), {})
    a = ALL["ru"]["hrv"]
    assert a.title in text and a.summary in text and t("ru", "kb.disclaimer") in text
    assert a.body.split("\n")[0] not in text                                    # the full text stays on the site
    (button,) = [b for row in kw["reply_markup"].inline_keyboard for b in row]
    assert button.url == "https://secondwind.vlant.me/ru/articles/hrv/" and kw["parse_mode"] == "HTML"
