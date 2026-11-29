"""Methods as separate articles in both languages (kb/<lang>/methods/). Written before the code.

The methods used to be one English page (docs/methods.md). Each method is now its own article,
in Russian and English, on the site under /methods/; the numbers in both languages must match
the code, so a translation cannot fall behind a change of a coefficient."""

import pytest

from secondwind.core import baselines, estimates, kb, nutrition

IDS = {"training-load", "readiness", "training-status", "recovery-time", "hr-zones", "personal-norms",
       "nutrition", "predictions", "performance-condition"}


def test_every_method_exists_in_both_languages():
    for lang in ("ru", "en"):
        got = kb.methods(lang)
        assert set(got) == IDS, lang
        for m in got.values():
            assert m.title and m.summary and m.body and m.sources, (lang, m.id)
            assert "(а)" not in m.body + m.summary, (lang, m.id)


def _has(text: str, number) -> bool:
    s = str(number)
    return s in text or s.replace(".", ",") in text                         # Russian writes 0,25


@pytest.mark.parametrize("lang", ["ru", "en"])
def test_the_numbers_match_the_code_in_both_languages(lang):
    readiness = kb.methods_text(lang, "readiness")
    for wgt in estimates.READINESS_WEIGHTS.values():
        assert _has(readiness, wgt), (lang, wgt)
    recovery = kb.methods_text(lang, "recovery-time")
    for n in (estimates.RECOVERY_PER_LOAD_H, estimates.RECOVERY_MAX_H, int(estimates.RECOVERY_BASE_H),
              estimates.RECOVERY_MIN_LOAD):
        assert _has(recovery, n), (lang, n)
    norms = kb.methods_text(lang, "personal-norms")
    for n in (baselines.K, baselines.MIN_DAYS, baselines.WINDOW_DAYS):
        assert _has(norms, n), (lang, n)
    food = kb.methods_text(lang, "nutrition")
    assert _has(food, nutrition.ACTIVITY_FACTOR) and "Mifflin" in food
    assert "Riegel" in kb.methods_text(lang, "predictions") or "Ригел" in kb.methods_text(lang, "predictions")


def test_method_links_go_to_the_canonical_site():
    assert kb.method_url("readiness", "ru") == "https://secondwind.vlant.me/ru/methods/readiness/"
    assert kb.method_url("readiness", "en") == "https://secondwind.vlant.me/methods/readiness/"


def test_methods_are_not_explain_articles():
    assert not IDS & {a for a in kb.articles("en", reviewed_only=False)} - {"nutrition"}
    assert "readiness" not in kb.articles("en", reviewed_only=False)
