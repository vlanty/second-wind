"""Nutrition calculator and the athlete's sex (item 7, docs/methods.md). Written before the code."""

import asyncio
from datetime import date
from pathlib import Path

import pytest

from secondwind.apps.bot import handlers, user_ui
from secondwind.core import assistant, nutrition
from secondwind.core.athlete import PROFILE_FIELDS, athlete_note
from secondwind.core.i18n import t
from secondwind.core.router import route

TODAY = date(2026, 11, 29)
MAN = {"age": 40, "weight_kg": 70, "height_cm": 178, "sex": "male"}


# ── the calculation ───────────────────────────────────────────────────────────
def test_mifflin_st_jeor():
    assert nutrition.bmr(MAN) == pytest.approx(10 * 70 + 6.25 * 178 - 5 * 40 + 5)
    assert nutrition.bmr({**MAN, "sex": "female"}) == pytest.approx(10 * 70 + 6.25 * 178 - 5 * 40 - 161)
    assert nutrition.bmr({**MAN, "sex": None}) is None
    assert nutrition.missing({"age": 40}) == ["weight_kg", "height_cm", "sex"]


def test_daily_needs_follow_the_training_of_the_last_week():
    n = nutrition.daily(MAN, exercise_kcal_7d=3500, training_h_7d=7)
    assert n.kcal == pytest.approx(nutrition.bmr(MAN) * 1.2 + 500)
    assert (n.carbs_g_per_kg, n.protein_g_per_kg) == ((5, 7), (1.2, 2.0))     # about an hour a day
    assert nutrition.daily(MAN, 700, 3).carbs_g_per_kg == (3, 5)
    assert nutrition.daily(MAN, 9000, 14).carbs_g_per_kg == (6, 10)


@pytest.mark.parametrize("hours,band", [(0.75, "short"), (1.5, "medium"), (3, "long")])
def test_during_exercise_bands(hours, band):
    assert nutrition.during_band(hours) == band


# ── questions ─────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("text,mode", [
    ("сколько мне нужно калорий в день?", "daily"), ("сколько углеводов мне есть в день", "daily"),
    ("сколько белка мне нужно", "daily"), ("how many calories do I need per day", "daily"),
    ("сколько углеводов в час на длинной?", "during"), ("сколько пить на тренировке", "during"),
    ("сколько гелей брать на полумарафон", "during"), ("how many carbs per hour on a long run", "during"),
])
def test_nutrition_questions_are_answered_from_the_data(text, mode):
    r = route(text, "ru", TODAY)
    assert (r.key, r.params.get("mode")) == ("calc.nutrition", mode), r


@pytest.mark.parametrize("text", ["сколько калорий в гречке", "что съесть перед стартом", "почему я набираю вес",
                                  "сколько белка в твороге", "what should I eat before a race"])
def test_other_food_questions_go_to_the_model(text):
    assert route(text, "ru", TODAY).key != "calc.nutrition"


def test_the_duration_is_read_when_given():
    assert route("сколько углеводов на тренировку 2 часа", "ru", TODAY).params["hours"] == 2
    assert route("сколько пить на марафоне", "ru", TODAY).params["hours"] is None


class Reader:
    def get_workouts(self, start, end, sport="all", sort="date", limit=100):
        return [{"calories": 500, "duration_seconds": 3600}] * 7


class Upd:
    effective_chat = type("C", (), {"id": 42})()


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "42")
    monkeypatch.setenv("OWNER_USER_ID", "u-1")
    monkeypatch.setattr(handlers, "_bq", lambda update: Reader())


def answer(text, profile):
    return handlers._fast_answer(Upd(), route(text, "ru", TODAY), {"profile": profile})[0]


def test_daily_answer(env):
    text = answer("сколько мне нужно калорий в день?", MAN)
    kcal = round(nutrition.bmr(MAN) * 1.2 + 500)
    assert f"{kcal}" in text and "Миффлин" in text and t("ru", "est.label") in text and "350–490" in text
    assert "1,2–2,0 г/кг" in text


def test_without_a_full_profile_it_asks_for_it(env):
    text = answer("сколько мне нужно калорий в день?", {"age": 40})
    assert "/profile" in text and t("ru", "prof.height_cm") in text and t("ru", "prof.sex") in text


def test_during_answer_needs_no_profile(env):
    text = answer("сколько углеводов на тренировку 2 часа", {})
    assert "30–60" in text and "400–800" in text


# ── the profile and the model ─────────────────────────────────────────────────
def test_height_is_a_profile_field_and_sex_has_buttons():
    assert PROFILE_FIELDS["height_cm"][2] == "int"
    text, kb = user_ui.render_profile("ru", MAN)
    assert t("ru", "prof.sex.male") in text and "178" in text
    callbacks = [b.callback_data for row in kb.inline_keyboard for b in row]
    assert "prof:edit:sex" in callbacks and "prof:edit:height_cm" in callbacks
    _, choice = user_ui.sex_keyboard("ru")
    assert [b.callback_data for row in choice.inline_keyboard for b in row] == ["prof:sex:male", "prof:sex:female",
                                                                                 "prof:sex:none"]


def test_the_model_learns_the_sex_only_when_given():
    assert "Sex: female" in athlete_note({**MAN, "sex": "female"}, None, TODAY)
    assert "Sex" not in athlete_note({"age": 40}, None, TODAY)
    assert "unless the athlete note gives" in assistant.PERSONA.lower()


def test_pressing_a_sex_button_stores_it(monkeypatch):
    from secondwind.adapters.state.memory import MemoryStore
    store = MemoryStore()
    for k, v in {"TELEGRAM_CHAT_ID": "42", "OWNER_USER_ID": "u-1", "BOT_LANGUAGE": "ru"}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(handlers, "_store", lambda: store)
    monkeypatch.setattr(handlers, "_athlete_inputs", lambda update: {})

    class Q:
        data = "prof:sex:female"

        async def answer(self):
            pass

        async def edit_message_text(self, *a, **kw):
            pass

    class U:
        effective_user = None
        callback_query = Q()
        effective_chat = type("C", (), {"id": 42})()

        class effective_message:
            @staticmethod
            async def reply_text(text, **kw):
                pass

    asyncio.run(handlers.on_button(U(), None))
    assert store.get_user("u-1")["profile"]["sex"] == "female"
    Q.data = "prof:sex:none"
    asyncio.run(handlers.on_button(U(), None))
    assert "sex" not in store.get_user("u-1")["profile"]


def test_the_methods_page_describes_nutrition():
    doc = (Path(__file__).resolve().parent.parent / "docs" / "methods.md").read_text(encoding="utf-8")
    assert "## Nutrition" in doc and "Mifflin" in doc and "ACSM" in doc and str(nutrition.ACTIVITY_FACTOR) in doc
