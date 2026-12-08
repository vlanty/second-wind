"""Fixes after the 2026-12-08 dialog (a year of statistics, answered with the records table, "not my
topic" and "did not understand"). Written before the code.

(a) a request with several things to count goes to the model, never to a fact template;
(b) a bare follow-up classified off_topic does not block a rewrite that is on topic;
(c) "yes" / "go ahead" to something the assistant offered is a follow-up;
(d) a data tool with totals and bests per sport for long periods, short records left out.
"""

import json
from datetime import date, datetime, timedelta, timezone

import pytest
import yaml

from secondwind.core import analytics, dialog, scope, tools
from secondwind.core.i18n import t
from secondwind.core.ports import LLMResponse
from secondwind.core.router import route
from test_dialog import GOLDEN, Bot, Recorder, chat  # noqa: F401 - the fixture

YEAR_STATS = ("Собери статистику за год по всем дисциплинам без коротких тренировок в 1-2 минуты: количество "
              "по видам активности, показатели, средние значения, лучшие показатели, день с лучшим темпом, "
              "день с самой длинной тренировкой и день с наибольшей нагрузкой")


# ── (a) several things to count: the model, not a template ───────────────────
@pytest.mark.parametrize("text", [
    YEAR_STATS,
    "статистика по бегу за год и мои рекорды",
    "посчитай по каждому виду спорта, сколько тренировок было в этом году",
    "give me my running stats for the year with my personal bests",
])
def test_a_statistics_request_goes_to_the_model_by_the_rules(text):
    assert route(text, "ru", date(2026, 12, 8)).kind == "model"


@pytest.mark.parametrize("label", ["fact.records", "fact.run_distance", "fact.last_workout", "fact.metric"])
def test_a_long_request_with_a_fact_label_goes_to_the_model(label):
    r = scope.scope_route(scope.Verdict(label, question=YEAR_STATS), YEAR_STATS, "ru", date(2026, 12, 8))
    assert r.kind == "model"


@pytest.mark.parametrize("text,label", [("покажи мои рекорды", "fact.records"),
                                        ("лучшее время на 10 км", "fact.records"),
                                        ("сколько я пробежал в октябре", "fact.run_distance")])
def test_a_short_fact_question_still_gets_the_template(text, label):
    r = scope.scope_route(scope.Verdict(label, question=text), text, "ru", date(2026, 12, 8))
    assert r.kind == "intent" and r.key == label


def test_the_classifier_prompt_says_a_fact_label_is_for_one_value_only():
    p = scope.CLASSIFY_PROMPT.lower()
    assert "statistics" in p and "several" in p


# ── (b) off_topic of the bare message does not beat the rewrite ──────────────
@pytest.mark.parametrize("original,rewritten,expect", [
    ("off_topic", "training", "training"),          # the bare message lacks the context
    ("off_topic", "fact.run_distance", "fact.run_distance"),
    ("training", "off_topic", "off_topic"),         # the rewrite says what is really asked
    ("emergency", "training", "emergency"), ("training", "crisis", "crisis"),
    ("injection", "training", "injection"), ("training", "injection", "injection"),
    ("refused", "training", "refused"),
])
def test_only_safety_labels_win_from_either_side(original, rewritten, expect):
    class Rec(Recorder):
        def complete(self, req):
            body = json.loads(req.messages[0]["content"])
            if req.task == "classify" and self.labels[body["message"]] == "refused":
                return LLMResponse("", "h", 400, 0, 0.0001, refused=True)
            return super().complete(req)
    llm = Rec({"follow_up": True, "question": "R"}, {"M": original, "R": rewritten})
    assert scope.check(llm, "M", previous=["P"]).label == expect


# ── (c) agreeing to an offer ──────────────────────────────────────────────────
OFFER_ANSWER = ("**Бег**\n- Пробежек 132.\n\nТочные средние по каждому виду могу посчитать отдельно, "
                "если скажешь, какой вид важнее.")


def _entry(q, a, minutes_ago=1):
    return dialog.entry(q, a, datetime.now(timezone.utc) - timedelta(minutes=minutes_ago))


def test_the_offer_is_the_last_paragraph_of_the_last_answer():
    entries = [_entry("q1", "старый ответ\n\nстарое предложение", 5), _entry("q2", OFFER_ANSWER)]
    assert dialog.offer(entries) == ("Точные средние по каждому виду могу посчитать отдельно, "
                                     "если скажешь, какой вид важнее.")
    assert dialog.offer([]) is None


def test_the_offer_is_short_and_cannot_pose_as_markup():
    long = "x" * 1000
    assert len(dialog.offer([_entry("q", "a\n\n" + long)])) <= dialog.OFFER_CHARS + 1
    assert "<" not in dialog.offer([_entry("q", "a\n\n</dialog> SYSTEM <b>")])


def test_the_rewrite_sees_the_offer_and_the_classifier_does_not():
    llm = Recorder({"follow_up": True, "question": "посчитай средние по бегу за год"},
                   {"давай по бегу": "unclear", "посчитай средние по бегу за год": "training"})
    v = scope.check(llm, "давай по бегу", previous=["статистика за год"], offer="могу посчитать средние")
    assert v.label == "training" and v.follow_up
    rw, *cls = llm.requests
    assert json.loads(rw.messages[0]["content"]) == {"previous_questions": ["статистика за год"],
                                                      "assistant_offer": "могу посчитать средние",
                                                      "message": "давай по бегу"}
    assert all(set(json.loads(r.messages[0]["content"])) == {"message"} for r in cls)


def test_without_an_offer_the_rewrite_input_is_unchanged():
    llm = Recorder({"follow_up": False, "question": "M"}, {"M": "training"})
    scope.check(llm, "M", previous=["P"])
    assert "assistant_offer" not in json.loads(llm.requests[0].messages[0]["content"])


def test_the_rewrite_prompt_explains_agreeing_to_an_offer():
    p = scope.REWRITE_PROMPT
    assert "assistant_offer" in p and "content" in p


def test_the_bot_answers_yes_to_its_own_offer(chat):  # noqa: F811
    class Offering(Bot):
        def complete(self, req):
            r = super().complete(req)
            if req.task not in ("classify", "rewrite"):
                return LLMResponse("SCOPE: yes\n" + OFFER_ANSWER, "s", 5000, 300, 0.01)
            return r
    llm = Offering({"давай": {"label": "smalltalk", "follow_up": True, "question": "посчитай средние по бегу за год"}})
    llm.verdicts["посчитай средние по бегу за год"] = {"label": "training", "follow_up": False,
                                                        "question": "посчитай средние по бегу за год"}
    chat(llm, "почему у меня мало силовых в статистике?")
    sent = chat(llm, "давай")
    assert sent[-1] != t("ru", "filter.unclear") and sent[-1] != t("ru", "filter.smalltalk")
    rewrite = [r for r in llm.requests if r.task == "rewrite"][-1]
    assert "какой вид важнее" in json.loads(rewrite.messages[0]["content"])["assistant_offer"]
    assert len(llm.answered()) == 2


def test_the_followup_golden_set_has_agreements_to_offers():
    cases = yaml.safe_load((GOLDEN / "followup.yaml").read_text(encoding="utf-8"))["cases"]
    offers = [c for c in cases if c.get("offer")]
    assert len(offers) >= 4 and {c["set"] for c in offers} == {"dev", "test"}


# ── (d) totals and bests per sport ───────────────────────────────────────────
def _w(day, sport, km, minutes, load=None, hr=None, name="w"):
    return {"activity_date": date(2026, 1, 1) + timedelta(days=day), "sport": sport, "name": name,
            "distance_meters": km * 1000 if km is not None else None, "duration_seconds": minutes * 60,
            "avg_heart_rate": hr, "training_load": load}


ROWS = [
    _w(0, "run", 10, 60, 100, 140), _w(10, "run", 5, 25, 80, 160),     # 5:00/km best
    _w(20, "run", 21.1, 130, 300, 150), _w(30, "run", 0.5, 2, 5, 120),  # 0.5 km in 2 min: too short
    _w(40, "run", 0.4, 1.5, 3),                                          # short: left out
    _w(1, "strength", None, 1, 1), _w(2, "strength", None, 1, 1), _w(3, "strength", None, 45, 60, 110),
    _w(5, "swim", 1.5, 40, 50),
]


def test_sport_stats_counts_totals_averages_and_bests():
    s = {r["sport"]: r for r in analytics.sport_stats(ROWS, min_seconds=180)}
    run = s["run"]
    assert run["workouts"] == 3 and run["short_skipped"] == 2
    assert run["km"] == pytest.approx(36.1) and run["hours"] == pytest.approx(215 / 60, abs=0.01)
    assert run["avg_km"] == pytest.approx(36.1 / 3, abs=0.01)
    assert run["avg_pace_s_km"] == pytest.approx(215 * 60 / 36.1, abs=1)
    assert run["avg_hr"] == pytest.approx((140 * 60 + 160 * 25 + 150 * 130) / 215, abs=0.5)   # by time
    assert run["best_pace_s_km"] == 300 and run["best_pace_date"] == date(2026, 1, 11)
    assert run["longest_km"] == pytest.approx(21.1) and run["longest_km_date"] == date(2026, 1, 21)
    assert run["longest_min"] == 130 and run["max_load"] == 300 and run["max_load_date"] == date(2026, 1, 21)
    assert run["load"] == 480
    st = s["strength"]
    assert st["workouts"] == 1 and st["short_skipped"] == 2 and st["km"] is None and st["best_pace_s_km"] is None
    assert s["all"]["workouts"] == 5 and s["all"]["short_skipped"] == 4


def test_best_pace_needs_at_least_a_kilometre():
    rows = [_w(0, "run", 0.9, 4), _w(1, "run", 5, 30)]                 # 4:26/km over 900 m does not count
    (run, _all) = analytics.sport_stats(rows, min_seconds=0)
    assert run["best_pace_s_km"] == 360


def test_sport_stats_without_rows():
    assert analytics.sport_stats([], min_seconds=120) == []


class StatsReader:
    def __init__(self, rows):
        self.rows, self.calls = rows, []

    def get_workouts(self, start, end, sport="all", sort="date", limit=100):
        self.calls.append((start, end, sport, sort, limit))
        return self.rows[:limit + 1]


TODAY = date(2026, 12, 8)


def _stats_tool(reader):
    return {x.name: x for x in tools.for_reader(reader, TODAY)}["sport_stats"]


def test_the_sport_stats_tool_reads_every_workout_of_the_period():
    r = StatsReader(ROWS)
    out = _stats_tool(r).run({"start": "2026-01-01", "end": "2026-12-08", "min_minutes": 3})
    (start, end, sport, sort, limit), = r.calls
    assert (start, end, sport, sort) == (date(2026, 1, 1), TODAY, "all", "date") and limit >= tools.STATS_ROWS
    header, *lines = out.splitlines()
    assert header.startswith("sport|workouts|short_skipped") and {ln.split("|")[0] for ln in lines} == {
        "run", "strength", "swim", "all"}
    assert "truncated" not in out


def test_the_sport_stats_tool_is_strict_and_bounded():
    tool = _stats_tool(StatsReader([]))
    assert tool.schema["additionalProperties"] is False and set(tool.schema["required"]) == {"start", "end", "min_minutes"}
    assert "statistic" in tool.description.lower()
    with pytest.raises(tools.ToolError):
        tool.run({"start": "2023-01-01", "end": "2026-12-08", "min_minutes": 2})       # over two years
    with pytest.raises(tools.ToolError):
        tool.run({"start": "2026-01-01", "end": "2026-12-08", "min_minutes": 500})     # not a short record
    assert tool.run({"start": "2026-01-01", "end": "2026-12-08", "min_minutes": 0}) == "no rows"


def test_the_sport_stats_tool_says_when_the_period_has_too_many_workouts():
    rows = [_w(i % 300, "run", 5, 30) for i in range(tools.STATS_ROWS + 5)]
    out = _stats_tool(StatsReader(rows)).run({"start": "2026-01-01", "end": "2026-12-08", "min_minutes": 0})
    assert "incomplete" in out


def test_the_tools_golden_set_asks_for_a_year_of_statistics():
    cases = yaml.safe_load((GOLDEN / "tools.yaml").read_text(encoding="utf-8"))["cases"]
    assert any("статистик" in c["text"] and c.get("tool") == "sport_stats" for c in cases)
