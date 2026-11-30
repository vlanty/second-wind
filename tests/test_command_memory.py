"""Commands answered from the database leave their result in the short dialog history, so "why?"
after /compare is about that table. No model call for the command itself. Written before the code."""

import asyncio
from datetime import date

import pytest

from secondwind.adapters.state.memory import MemoryStore
from secondwind.apps.bot import handlers
from secondwind.core import dialog
from secondwind.core.i18n import t
from secondwind.core.ports import LLMResponse

TODAY = date.today()
ACT = dict(name="Morning_Run <easy>", type="running", source="garmin", activity_date=TODAY, distance_meters=10200,
           duration_seconds=3300, avg_pace_sec_per_km=323.5, avg_heart_rate=148, max_heart_rate=171,
           elevation_gain=85, calories=720, aerobic_te=3.4, anaerobic_te=1.1, training_load=142, vo2max=52)
PERIOD = dict(n=5, runs=2, secs=5400, elev=41, load=208, run_km=14.5, run_secs=5280, run_hr=140.2,
              z1=10, z2=60, z3=200, z4=70, z5=0, by_type={"running": 2, "strength_training": 3})
RECORDS = [dict(d=5000, span="all", activity_date=date(2026, 3, 14), name="Parkrun", secs=1472.0)]
COMMANDS = ["today", "week", "month", "records", "compare:week", "compare:month", "compare:4w", "compare:year"]
MARK = {"today": "10.2", "week": "10.2", "month": "14.5", "records": "24:32", "compare": "14.5"}


class Reader:
    acts = [ACT]

    def get_last_activity(self):
        return ACT

    def get_week_activities(self, weeks_back=0):
        return self.acts

    def get_health_last_days(self, days=14):
        return []

    def get_load_last_days(self, days=1):
        return []

    def get_source_status(self):
        return []

    def get_period(self, start, end):
        return dict(PERIOD)

    def get_records(self, since):
        return RECORDS

    def get_workouts(self, *a, **kw):
        return []


class LLM:
    def __init__(self):
        self.requests = []

    def complete(self, req):
        self.requests.append(req)
        if req.task == "rewrite":
            return LLMResponse('{"follow_up": true, "question": "почему объём бега на этой неделе такой"}', "h", 1, 1, 0.0)
        if req.task == "classify":
            return LLMResponse('{"label": "training"}', "h", 1, 1, 0.0)
        return LLMResponse("SCOPE: yes\nОТВЕТ", "s", 10, 5, 0.01)


class Msg:
    def __init__(self, text=""):
        self.text, self.sent, self.markups = text, [], []

    async def reply_text(self, text, **kw):
        self.sent.append(text)
        self.markups.append(kw.get("reply_markup"))


class Upd:
    effective_user = None
    callback_query = None

    def __init__(self, text=""):
        self.message = self.effective_message = Msg(text)
        self.effective_chat = type("C", (), {"id": 42})()


@pytest.fixture
def app(monkeypatch):
    llm, store, reader = LLM(), MemoryStore(), Reader()
    for k, v in {"OWNER_USER_ID": "u-1", "TELEGRAM_CHAT_ID": "42", "BOT_LANGUAGE": "ru",
                 "DATA_SOURCES": "garmin"}.items():
        monkeypatch.setenv(k, v)
    for name, fn in {"_store": lambda: store, "_llm": lambda: llm, "_context": lambda bq: "DATA",
                     "_bq": lambda update: reader, "_athlete_inputs": lambda update: {},
                     "_data_version": lambda update: ""}.items():
        monkeypatch.setattr(handlers, name, fn)
    llm.store, llm.reader = store, reader
    return llm


def run(command):
    u = Upd()
    if command.startswith("compare:"):
        asyncio.run(handlers._send_compare(u, command.split(":")[1]))
    else:
        asyncio.run(handlers.COMMANDS[command](u, None))
    return u.message


@pytest.mark.parametrize("command", COMMANDS)
def test_the_result_is_remembered_as_plain_text_without_a_model_call(app, command):
    msg = run(command)
    (e,) = app.store.get_dialog("u-1")
    assert app.requests == []
    assert e["q"] == t("ru", "asked." + command.replace(":", ".")) and not e["q"].startswith("asked.")
    assert MARK[command.split(":")[0]] in e["a"] and len(e["a"]) <= dialog.ANSWER_CHARS
    assert not any(x in e["a"] for x in ("<pre>", "<b>", "*", "\\_"))
    assert all(m is None for m in msg.markups)                       # no "More" under numbers


@pytest.mark.parametrize("command", COMMANDS)
def test_the_questions_exist_in_english(command):
    key = "asked." + command.replace(":", ".")
    assert t("en", key) not in (key, t("ru", key))


def test_a_follow_up_gets_the_numbers(app):
    run("compare:week")
    asyncio.run(handlers.on_text(Upd("а почему?"), None))
    content = app.requests[-1].messages[0]["content"]
    assert "<dialog>" in content and t("ru", "asked.compare.week") in content and "14.5" in content


def test_a_long_week_is_kept_compact_with_the_totals_first(app):
    app.reader.acts = [dict(ACT, name=f"Run number {i}") for i in range(40)]
    run("week")
    a = app.store.get_dialog("u-1")[0]["a"]
    assert len(a) <= dialog.ANSWER_CHARS and "40" in a.splitlines()[0]
    shown = sum("Run number" in line for line in a.splitlines())
    assert 5 <= shown < 40 and str(40 - shown) in a.splitlines()[-1]


def test_an_empty_week_is_remembered_too(app):
    app.reader.acts = []
    run("week")
    assert app.store.get_dialog("u-1")[0]["a"] == t("ru", "week.empty")


@pytest.mark.parametrize("command", COMMANDS)
def test_a_command_answers_even_when_the_memory_is_down(app, monkeypatch, command):
    def broken(*a, **kw):
        raise RuntimeError("down")
    monkeypatch.setattr(app.store, "add_dialog", broken)
    assert run(command).sent
