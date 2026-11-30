"""The watch maker named in bot texts comes from the enabled data sources, not from the code.
Written before the code."""

import re

import pytest

from secondwind.core import athlete, i18n, vendors
from secondwind.core.i18n import t
from secondwind.core.registry import registry

LANGS = ("ru", "en")
VENDOR_KEYS = sorted(k for k, v in i18n._LOCALES["en"].items() if "{vendor}" in v)


def test_no_text_names_a_vendor_in_the_locales():
    names = [s["name"] for s in registry().sources.values() if s.get("name")]
    for lang in LANGS:
        for key, text in i18n._LOCALES[lang].items():
            assert not any(n in text for n in names), (lang, key)


def test_every_vendor_text_has_both_languages_and_a_generic_form():
    assert "est.label" in VENDOR_KEYS and len(VENDOR_KEYS) >= 12
    for lang in LANGS:
        for key in VENDOR_KEYS:
            text, generic = i18n._LOCALES[lang][key], i18n._LOCALES[lang][key + ".generic"]
            assert "{vendor}" in text and "{vendor}" not in generic, (lang, key)
            assert set(re.findall(r"{\w+}", generic)) == set(re.findall(r"{\w+}", text)) - {"{vendor}"}, (lang, key)


def test_the_name_follows_the_enabled_source(monkeypatch):
    monkeypatch.setenv("DATA_SOURCES", "garmin")
    assert t("ru", "est.label") == "наша оценка, не Garmin"
    assert t("en", "est.label") == "our estimate, not Garmin's"
    monkeypatch.setitem(registry().sources, "acme", {"code": "acme", "status": "supported", "name": "Acme", "watch": True})
    monkeypatch.setenv("DATA_SOURCES", "acme")
    assert t("ru", "est.label") == "наша оценка, не Acme"
    assert "Acme" in t("en", "rec.footer")
    monkeypatch.setenv("DATA_SOURCES", "acme,garmin")
    assert vendors.name() == "Acme / Garmin"


@pytest.mark.parametrize("value", ["", "calculated", "unknown-source"])
def test_without_a_known_watch_the_text_stays_neutral(monkeypatch, value):
    monkeypatch.setenv("DATA_SOURCES", value)
    assert vendors.name() is None
    for lang in LANGS:
        for key in VENDOR_KEYS:
            kw = {k: "1" for k in re.findall(r"{(\w+)}", i18n._LOCALES[lang][key]) if k != "vendor"}
            assert "Garmin" not in t(lang, key, **kw) and "{" not in t(lang, key, **kw), (lang, key)


def test_the_model_note_names_the_enabled_watch(monkeypatch):
    monkeypatch.setitem(registry().sources, "acme", {"code": "acme", "status": "supported", "name": "Acme", "watch": True})
    monkeypatch.setenv("DATA_SOURCES", "acme")
    z = athlete.Zones([(100, 120)] * 5, "watch", "percent_max_hr", as_of="2026-11-01")
    note = athlete.athlete_note({}, None, __import__("datetime").date(2026, 11, 30), z, garmin_resting_hr=50)
    assert "Acme" in note and "Garmin" not in note
