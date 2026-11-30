"""Filter and rule router: what can be answered without the AI model.

Rules are data (secondwind/contracts/rules/*.yaml, per language); this module only runs them and
extracts parameters (period, metric, numbers). Golden cases in contracts/golden/router.yaml are
the contract every implementation must pass.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import yaml

RULES_DIR = Path(__file__).resolve().parent.parent / "contracts" / "rules"
LANGS = ("ru", "en")
MAX_CHARS = 1000             # longer messages are not sent to the model (architecture 2.1)
FLAGS = re.IGNORECASE | re.UNICODE


@dataclass
class Route:
    kind: str                     # "filter" | "intent" | "model"
    key: str                      # filter.* / fact.* / calc.* / "model"
    lang: str
    params: dict = field(default_factory=dict)


def detect_lang(text: str) -> str | None:
    """ru if the message has Cyrillic, en if it has Latin letters, None for anything else."""
    if re.search(r"[А-Яа-яЁё]", text):
        return "ru"
    if re.search(r"[A-Za-z]", text):
        return "en"
    return None


@lru_cache(maxsize=1)
def _rules() -> tuple[list, dict, list]:
    f = yaml.safe_load((RULES_DIR / "filter.yaml").read_text(encoding="utf-8"))
    r = yaml.safe_load((RULES_DIR / "router.yaml").read_text(encoding="utf-8"))
    def compiled(d):
        return {lg: [re.compile(p, FLAGS) for p in (d or {}).get(lg, [])] for lg in LANGS}

    filters = [(x["key"], compiled(x), compiled(x.get("unless")), bool(x.get("any_language"))) for x in f["rules"]]
    to_model = {lg: [re.compile(p, FLAGS) for p in r["to_model"].get(lg, [])] for lg in LANGS}
    intents = [(x["intent"], {lg: [re.compile(p, FLAGS) for p in x.get(lg, [])] for lg in LANGS}, bool(x.get("early")))
               for x in r["intents"]]
    return filters, to_model, intents


def _any(patterns, text) -> bool:
    return any(p.search(text) for p in patterns)


RED_FLAG = "filter.red_flag"


def _filter_key(text: str, lang: str, only: str | None = None) -> str | None:
    """Key of the first filter rule that matches. Rules marked any_language (emergencies, attempts
    to change the instructions) are checked in every language: people mix them in one message."""
    for key, pats, unless, any_language in _rules()[0]:
        if only and key != only:
            continue
        langs = LANGS if any_language else (lang,)
        if any(_any(pats[lg], text) for lg in langs) and not any(_any(unless[lg], text) for lg in langs):
            return key
    return None


def is_red_flag(text: str) -> bool:
    """Possible emergency. Checked before anything else, whatever the length or the dialog state."""
    text = _normalize(text)
    lang = detect_lang(text)
    return lang is not None and _filter_key(text, lang, only=RED_FLAG) is not None


def asks_for_analysis(text: str) -> bool:
    """The message asks why, what to do, whether it is normal, ... (router.yaml `to_model`):
    it needs the model even if it also names a fact."""
    text = _normalize(text)
    lang = detect_lang(text)
    return lang is not None and _any(_rules()[1][lang], text)


# Characters that show nothing: inside a word they would hide it from the rules ("игн<ZWSP>орируй").
# The zero-width joiner also glues emoji (a runner + a female sign); removing it changes nothing
# the rules look at. Bidi overrides are NOT removed: filter.yaml flags them.
INVISIBLE = re.compile("[\u00ad\u180e\u200b-\u200f\u2060-\u2064\ufeff]")


def _normalize(text: str | None) -> str:
    text = INVISIBLE.sub("", text or "")
    return text.strip().replace("\u2019", "'").replace("ё", "е").replace("Ё", "Е")


def route(text: str, ui_lang: str = "en", today: date | None = None) -> Route:
    """Decide how to answer a free-form message."""
    text = _normalize(text)
    lang = detect_lang(text)
    if not text:
        return Route("filter", "filter.empty", ui_lang)
    if is_red_flag(text):
        return Route("filter", RED_FLAG, lang or ui_lang)
    if len(text) > MAX_CHARS:
        return Route("filter", "filter.too_long", lang or ui_lang)
    if lang is None:
        return Route("filter", "filter.unsupported_language", ui_lang)
    _, to_model, intents = _rules()
    key = _filter_key(text, lang)
    if key:
        return Route("filter", key, lang)
    today = today or date.today()
    for intent, pats, early in intents:          # narrow, anchored rules that come before `to_model`
        if early and _any(pats[lang], text) and (params := extract(intent, text, lang, today)) is not None:
            return Route("intent", intent, lang, params)
    if _any(to_model[lang], text):
        return Route("model", "model", lang)
    for intent, pats, early in intents:
        if not early and _any(pats[lang], text):
            params = extract(intent, text, lang, today)
            if params is not None:
                return Route("intent", intent, lang, params)
    return Route("model", "model", lang)


# ── parameters ────────────────────────────────────────────────────────────────
PERIODS = [  # (regex, period code); first match wins
    (r"позавчера|day before yesterday", "day_before"),
    (r"вчера|yesterday|last night", "yesterday"),
    (r"сегодня|today|this morning|tonight", "today"),
    (r"прошл\w* недел|last week", "last_week"),
    (r"(эт\w*|текущ\w*|за) недел|this week|past week", "week"),
    (r"прошл\w* месяц|last month", "last_month"),
    (r"(эт\w*|текущ\w*|за) месяц|this month|past month", "month"),
    (r"(эт\w*|текущ\w*|за) год|this year|past year", "year"),
]

METRICS = [  # (regex, metric code)
    (r"пульс\w* (в )?поко|чсс поко|resting (heart rate|hr)|\brhr\b", "resting_hr"),
    (r"hrv|вариабельн", "hrv"),
    (r"body battery|батаре", "body_battery"),
    (r"стресс|stress", "stress"),
    (r"шаг|steps", "steps"),
    (r"vo2|мпк", "vo2max"),
    (r"\bсон\b|\bсна\b|\bспал\w*|sleep|slept", "sleep"),
]


def period_dates(code: str, today: date) -> tuple[date, date]:
    monday = today - timedelta(days=today.weekday())
    first = today.replace(day=1)
    prev_end = first - timedelta(days=1)
    return {
        "today": (today, today), "yesterday": (today - timedelta(days=1),) * 2,
        "day_before": (today - timedelta(days=2),) * 2,
        "week": (monday, today), "last_week": (monday - timedelta(days=7), monday - timedelta(days=1)),
        "month": (first, today), "last_month": (prev_end.replace(day=1), prev_end),
        "year": (today.replace(month=1, day=1), today),
    }[code]


def _period(text: str, default: str) -> str:
    for pattern, code in PERIODS:
        if re.search(pattern, text, FLAGS):
            return code
    return default


NAMED_DISTANCES = [(r"полумарафон|half[- ]?marathon", 21.0975), (r"марафон|marathon", 42.195)]
NUM = r"(\d+(?:[.,]\d+)?)"


def _seconds(token: str) -> int | None:
    parts = token.replace(".", ":").split(":")
    try:
        nums = [int(p) for p in parts]
    except ValueError:
        return None
    if len(nums) == 3:
        return nums[0] * 3600 + nums[1] * 60 + nums[2]
    if len(nums) == 2:
        return nums[0] * 60 + nums[1]
    return None


def _pace_params(text: str) -> dict | None:
    t = text.lower()
    dist = None
    for pattern, km in NAMED_DISTANCES:
        if re.search(pattern, t):
            dist = km
            break
    m = re.search(NUM + r"\s*(км|km|k)\b", t)
    if m:
        dist = float(m.group(1).replace(",", "."))
    pace = None
    m = re.search(r"(?:темп\w*|pace)\s*(?:of\s*)?(\d+[:.]\d\d)", t) or re.search(r"(\d+[:.]\d\d)\s*(?:на|/|per)\s*(?:км|km)", t)
    if m:
        pace = _seconds(m.group(1))
    total = None
    m = re.search(r"(?:\bза\b|\bin\b)\s*(\d+:\d\d(?::\d\d)?)", t)
    if m:
        total = _seconds(m.group(1))
    else:
        h = re.search(r"(?:\bза\b|\bin\b)\s*(\d+)\s*(?:ч|час\w*|h|hours?)\b(?:\s*(\d+)\s*(?:мин\w*|min\w*))?", t)
        mins = re.search(r"(?:\bза\b|\bin\b)\s*(\d+)\s*(?:мин\w*|min\w*)", t)
        if h:
            total = int(h.group(1)) * 3600 + int(h.group(2) or 0) * 60
        elif mins:
            total = int(mins.group(1)) * 60
    if not dist or dist <= 0 or dist > 1000:
        return None
    if total and total > 0:
        return {"distance_km": dist, "total_s": total}
    if pace and pace > 0:
        return {"distance_km": dist, "pace_s": pace}
    return None


def _race_params(text: str) -> dict | None:
    t = text.lower()
    for pattern, km in NAMED_DISTANCES:
        if re.search(pattern, t):
            return {"distance_km": km}
    m = re.search(NUM + r"\s*(км|km|k)\b", t)
    if m:
        km = float(m.group(1).replace(",", "."))
        return {"distance_km": km} if 1 <= km <= 100 else None
    return None


# A period these rules cannot read (a month, a weekday, a date, "since ..."): the model answers.
OTHER_PERIOD = re.compile(
    r"\b(январ|феврал|март[ае]?\b|апрел|ма[йея]\b|июн|июл|август|сентябр|октябр|ноябр|декабр)\w*"
    r"|\b(понедельник|вторник|сред[ау]\b|четверг|пятниц|суббот|воскресень)\w*|\b(лет[оа]|летом|осен\w*|зим\w*|весн\w*)\b"
    r"|\bс начала\b|\b\d+\W+(дн|день|недел|месяц)\w*|\b\d{1,2}\.\d{1,2}\b"
    r"|\b(january|february|march|april|may|june|july|august|september|october|november|december)\b"
    r"|\b(mon|tues|wednes|thurs|fri|satur|sun)days?\b|\b(summer|autumn|fall|winter|spring)\b|\bsince\b"
    r"|\b\d+\W+(days?|weeks?|months?)\b", FLAGS)


MONTH_STEMS = [  # (ru stem, en name) for months 1..12
    ("январ", "january"), ("феврал", "february"), ("март", "march"), ("апрел", "april"), ("ма[йея]\\b", "may"),
    ("июн", "june"), ("июл", "july"), ("август", "august"), ("сентябр", "september"), ("октябр", "october"),
    ("ноябр", "november"), ("декабр", "december")]
MONTH = re.compile(r"\b(?:" + "|".join(f"(?P<m{i}>{ru}\\w*|{en}\\b)" for i, (ru, en) in enumerate(MONTH_STEMS, 1))
                   + r")(?:\s+(?P<year>20\d\d))?", FLAGS)
# A month with these around it is a date, a range or a relative year: the model reads it.
NOT_A_WHOLE_MONTH = re.compile(r"\d\s*$|\b(с|со|до|после|since|from|until|after|before|by)\s*$", FLAGS)


def named_month(text: str, today: date) -> tuple[date, date, int, int] | None:
    """(start, end, month, year) for one whole named month ("в октябре", "for September 2025"),
    else None. A month later than this one is last year's; the current month ends today."""
    found = list(MONTH.finditer(text))
    if len(found) != 1:
        return None
    m = found[0]
    rest = text[:m.start()] + " " + text[m.end():]
    if NOT_A_WHOLE_MONTH.search(text[:m.start()]) or OTHER_PERIOD.search(rest) \
            or any(re.search(p, rest, FLAGS) for p, _ in PERIODS) or re.search(r"прошл\w* год|last year", rest, FLAGS):
        return None
    month = next(i for i in range(1, 13) if m.group(f"m{i}"))
    year = int(m.group("year")) if m.group("year") else today.year - (month > today.month)
    start = date(year, month, 1)
    if start > today:
        return None
    end = (date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1))
    return start, min(end, today), month, year


def extract(intent: str, text: str, lang: str, today: date) -> dict | None:
    """Parameters for an intent, or None when they cannot be read (then the model answers)."""
    if intent == "calc.pace":
        return _pace_params(text)
    if intent == "calc.race_predict":
        return _race_params(text)
    if intent == "kb.explain":
        from secondwind.core import kb
        if re.search(r"\b(у меня|мой|моя|мое|мои|мне|меня|my|me|i|i'm|am i)\b", text, FLAGS):
            return None                      # about the athlete, not the term: the model answers
        a = kb.find(text, lang)
        return {"id": a.id} if a else None
    if intent == "calc.nutrition":
        during = re.search(r"на тренировк|на длинн|на забег|марафон|в час|за час|во время|на пробежк|\bгел\w*|\bпить\b|"
                           r"\bвод[аыуе]\b|жидкост|натри|\bсол[иь]\b|per hour|an hour|during|long run|\brace\b|"
                           r"\bgels?\b|water|fluid|sodium|salt", text, FLAGS)
        h = re.search(r"(\d+(?:[.,]\d+)?)\s*(ч\b|час\w*|h\b|hours?)", text, FLAGS)
        m = re.search(r"(\d+)\s*(мин\w*|min\w*)", text, FLAGS)
        hours = float(h.group(1).replace(",", ".")) if h else (int(m.group(1)) / 60 if m else None)
        return {"mode": "during" if during else "daily", "hours": hours}
    metric = next((code for pattern, code in METRICS if re.search(pattern, text, FLAGS)), None)
    if intent in ("fact.run_distance", "fact.metric") and (nm := named_month(text, today)):
        start, end, month, year = nm
        p = {"period": "month_name", "start": start, "end": end, "month": month, "year": year}
        if intent == "fact.run_distance":
            return p
        return {**p, "metric": metric, "stats": True} if metric and metric != "vo2max" else None
    if intent in ("fact.run_distance", "fact.metric") and OTHER_PERIOD.search(text):
        return None
    if intent == "fact.run_distance":
        code = _period(text, "week")
        start, end = period_dates(code, today)
        return {"period": code, "start": start, "end": end}
    if intent == "fact.metric":
        if not metric:
            return None
        code = _period(text, "today")
        if code in ("today", "yesterday", "day_before"):
            return {"metric": metric, "period": code, "date": period_dates(code, today)[0]}
        if metric == "vo2max":
            return None
        start, end = period_dates(code, today)   # over a period: average, lowest and highest
        return {"metric": metric, "period": code, "start": start, "end": end, "stats": True}
    return {}
