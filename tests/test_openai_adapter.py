"""`LLM` adapter for the OpenAI Responses API. Written before the code."""

import json
import types
from datetime import date

import pytest

from secondwind.adapters.llm.claude import ClaudeLLM
from secondwind.adapters.llm.openai import TIER_MODELS, OpenAILLM, cost_usd
from secondwind.core import assistant, scope, tools
from secondwind.core.ports import Block, LLMRequest
from test_assistant import FakeClient as ClaudeClient
from test_tools import TODAY, Reader

LUNA, SOL, ASTRA = "gpt-6-luna", "gpt-6.2-sol", "gpt-6.2-astra"
NS = types.SimpleNamespace


def usage(input_=1000, output=100, read=0, write=0):
    return NS(input_tokens=input_, output_tokens=output,
              input_tokens_details=NS(cached_tokens=read, cache_write_tokens=write))


def text(t):
    return NS(type="message", content=[NS(type="output_text", text=t)])


def refusal(t="I can't help with that"):
    return NS(type="message", content=[NS(type="refusal", refusal=t)])


def call(call_id, name, args):
    return NS(type="function_call", call_id=call_id, name=name,
              arguments=args if isinstance(args, str) else json.dumps(args))


def reasoning():
    return NS(type="reasoning", id="rs_1", encrypted_content="opaque")


def resp(output, status="completed", reason=None, model=SOL, use=None):
    return NS(output=output, status=status, model=model, usage=use or usage(),
              incomplete_details=NS(reason=reason) if reason else None, error=None)


class Client:
    """Answers the given responses in order; with stream=True each comes as events."""

    def __init__(self, *responses):
        self.responses_, self.calls = list(responses), []
        self.responses = NS(create=self._create)

    def _create(self, **kw):
        self.calls.append({**kw, "input": list(kw["input"])})
        r = self.responses_[len(self.calls) - 1]
        if not kw.get("stream"):
            return r
        deltas = [NS(type="response.output_text.delta", delta=piece)
                  for item in r.output if item.type == "message"
                  for c in item.content if c.type == "output_text" for piece in (c.text[:2], c.text[2:])]
        last = "response.completed" if r.status == "completed" else f"response.{r.status}"
        return iter([NS(type="response.created"), *deltas, NS(type=last, response=r)])


def ask(question="как я?", **kw):
    return assistant.build_request(assistant.ASK_PROMPT, "DATA", "chat", "ru", question=question, **kw)


def llm(*responses):
    client = Client(*responses)
    return OpenAILLM(client=client), client


# ---- the request ----

def test_each_tier_has_its_model():
    assert TIER_MODELS == {"small": LUNA, "medium": SOL, "large": ASTRA}


def test_request_body_and_answer(monkeypatch):
    monkeypatch.delenv("MODEL_CHAT", raising=False)
    model, client = llm(resp([reasoning(), text(" ok ")]))
    out = model.complete(ask())
    (body,) = client.calls
    assert body["model"] == SOL and body["max_output_tokens"] == 3000 and body["reasoning"] == {"effort": "low"}
    assert body["store"] is False and "stream" not in body and "text" not in body and "timeout" not in body
    assert "instructions" not in body              # the system prompt must be cacheable
    developer, user = body["input"]
    assert developer["role"] == "developer" and "in Russian" in developer["content"][0]["text"]
    assert user["role"] == "user" and "как я?" in "".join(b["text"] for b in user["content"])
    assert out.text == "ok" and out.model == SOL and out.stop_reason == "end_turn" and not out.refused


def test_only_the_stable_part_of_a_question_is_marked_for_the_cache():
    model, client = llm(resp([text("ok")]))
    req = ask()
    model.complete(req)
    body = client.calls[0]
    assert body["prompt_cache_options"] == {"mode": "explicit", "ttl": "30m"}
    developer, user = body["input"]
    marked = [b for item in (developer, user) for b in item["content"] if "prompt_cache_breakpoint" in b]
    assert marked == [user["content"][0]] and marked[0]["prompt_cache_breakpoint"] == {"mode": "explicit"}
    assert len(user["content"][0]["text"]) == req.cache_prefix
    assert "".join(b["text"] for b in user["content"]) == req.messages[0]["content"]


def test_a_command_writes_no_cache_unless_the_core_asks():
    model, client = llm(resp([text("ok")]), resp([text("ok")]))
    model.complete(assistant.build_request(assistant.COACH_PROMPT, "DATA", "analysis", "en"))
    assert "prompt_cache_breakpoint" not in json.dumps(client.calls[0]["input"])
    assert client.calls[0]["prompt_cache_options"]["mode"] == "explicit"     # no implicit write either
    model.complete(LLMRequest(tier="small", system=[Block("S", cache=True)],
                              messages=[{"role": "user", "content": "q"}]))
    assert "prompt_cache_breakpoint" in client.calls[1]["input"][0]["content"][0]


def test_the_classifier_gets_a_strict_json_schema(monkeypatch):
    monkeypatch.delenv("MODEL_CLASSIFY", raising=False)
    model, client = llm(resp([text('{"label": "training"}')], model=LUNA))
    assert scope.classify(model, "hi").label == "training"
    body = client.calls[0]
    assert body["model"] == LUNA and body["timeout"] == scope.TIMEOUT_S and body["reasoning"] == {"effort": "low"}
    fmt = body["text"]["format"]
    assert fmt["type"] == "json_schema" and fmt["strict"] is True and fmt["name"] and fmt["schema"] == scope.SCHEMA


@pytest.mark.parametrize("schema", [scope.SCHEMA, scope.REWRITE_SCHEMA,
                                    *[t.schema for t in tools.for_reader(Reader(), TODAY)]])
def test_the_project_schemas_fit_the_strict_form(schema):
    assert schema["additionalProperties"] is False and set(schema["required"]) == set(schema["properties"])


# ---- a model name of the other vendor ----

def test_an_override_for_claude_is_ignored_by_openai():
    model, client = llm(resp([text("ok")]), resp([text("ok")]))
    req = LLMRequest(tier="medium", model="claude-opus-5-5", messages=[{"role": "user", "content": "q"}])
    model.complete(req)
    assert client.calls[0]["model"] == SOL
    req.model = "gpt-6.1-terra"
    model.complete(req)
    assert client.calls[1]["model"] == "gpt-6.1-terra"


def test_an_override_for_openai_is_ignored_by_claude():
    client = ClaudeClient()
    ClaudeLLM(client=client).complete(LLMRequest(tier="medium", model=ASTRA,
                                                 messages=[{"role": "user", "content": "q"}]))
    assert client.calls[0]["model"] == "claude-sonnet-5-5"


# ---- tokens and money ----

@pytest.mark.parametrize("name, p_in, p_out, p_read", [
    (LUNA, 0.10, 0.50, 0.01), (SOL, 2.00, 10.00, 0.10), (ASTRA, 8.00, 40.00, 0.40), ("gpt-6.1-terra", 1.00, 5.00, 0.05)])
def test_list_prices(name, p_in, p_out, p_read):
    million = 1_000_000
    assert cost_usd(name, million, 0) == pytest.approx(p_in)
    assert cost_usd(name, 0, million) == pytest.approx(p_out)
    assert cost_usd(name, 0, 0, cache_read=million) == pytest.approx(p_read)
    assert cost_usd(name, 0, 0, cache_write=million) == pytest.approx(p_in * 1.25)


def test_an_unknown_model_costs_nothing_but_is_counted():
    assert cost_usd("gpt-99", 10, 10) == 0.0


def test_cached_tokens_are_counted_apart_from_the_plain_input():
    model, _ = llm(resp([text("ok")], use=usage(10_000, 100, read=6_000, write=1_000)))
    out = model.complete(ask())
    assert (out.input_tokens, out.cache_read_tokens, out.cache_write_tokens, out.output_tokens) == (3000, 6000, 1000, 100)
    assert out.cost_usd == pytest.approx((3000 * 2 + 6000 * 0.10 + 1000 * 2 * 1.25 + 100 * 10) / 1_000_000)


# ---- refusals and cut answers ----

@pytest.mark.parametrize("response", [
    resp([refusal()]), resp([], status="incomplete", reason="content_filter")])
def test_a_refusal_raises(response):
    model, _ = llm(response)
    with pytest.raises(assistant.Refused):
        assistant.analyze(model, assistant.COACH_PROMPT, "DATA", "analysis", "en")


def test_a_cut_answer_says_max_tokens():
    model, _ = llm(resp([text("half")], status="incomplete", reason="max_output_tokens"))
    out = model.complete(ask())
    assert out.stop_reason == "max_tokens" and out.text == "half" and not out.refused


def test_a_failed_response_is_an_error():
    model, _ = llm(resp([], status="failed"))
    with pytest.raises(Exception):  # noqa: B017 - any error: the bot answers "try later"
        model.complete(ask())


# ---- streaming ----

def test_streaming_passes_each_piece_and_returns_the_whole_answer():
    model, client = llm(resp([reasoning(), text("SCOPE: yes\nпривет")]))
    pieces = []
    out = model.stream(ask(), pieces.append)
    assert client.calls[0]["stream"] is True
    assert "".join(pieces) == out.text == "SCOPE: yes\nпривет" and len(pieces) == 2 and out.input_tokens == 1000


@pytest.mark.parametrize("status", ["failed", None])
def test_a_broken_stream_is_an_error(status):
    class Broken(Client):
        def _create(self, **kw):
            events = [NS(type="response.output_text.delta", delta="a")]
            if status:
                events.append(NS(type="response.failed", response=resp([], status="failed")))
            return iter(events)
    with pytest.raises(Exception):  # noqa: B017
        OpenAILLM(client=Broken()).stream(ask(), lambda _t: None)


# ---- tools ----

OCTOBER = {"start": "2026-10-01", "end": "2026-10-31"}


def test_the_loop_runs_a_tool_and_returns_the_final_answer():
    first = resp([reasoning(), call("c1", "period_totals", OCTOBER)])
    model, client = llm(first, resp([text("SCOPE: yes\nВ октябре 16 км.")]))
    out = model.run_tools(ask("сколько в октябре?"), tools.for_reader(Reader(), TODAY))
    assert out.text == "SCOPE: yes\nВ октябре 16 км." and out.tool_calls == 1 and out.stop_reason == "end_turn"
    assert out.input_tokens == 2000 and out.output_tokens == 200 and out.cost_usd == pytest.approx(0.006)
    one, two = client.calls
    assert two["input"][:len(one["input"])] == one["input"]
    *returned, result = two["input"][len(one["input"]):]
    assert returned == first.output                              # reasoning and call go back, in order
    assert result["type"] == "function_call_output" and result["call_id"] == "c1" and "16.0" in result["output"]
    assert two["store"] is False and "previous_response_id" not in two
    declared = one["tools"]
    assert {t["name"] for t in declared} == {"daily_health", "workouts", "period_totals", "daily_load", "sport_stats"}
    assert all(t["type"] == "function" and t["strict"] is True and t["parameters"] and t["description"]
               for t in declared)
    assert "tool_choice" not in one


def test_the_loop_also_streams():
    model, _ = llm(resp([call("c1", "period_totals", OCTOBER)]), resp([text("SCOPE: yes\nок")]))
    pieces = []
    out = model.run_tools(ask(), tools.for_reader(Reader(), TODAY), pieces.append)
    assert "".join(pieces) == out.text and out.tool_calls == 1


@pytest.mark.parametrize("bad", [
    call("c1", "daily_health", {"start": "2026-01-01", "end": "2026-11-28"}),
    call("c1", "drop_tables", {}),
    call("c1", "period_totals", "{not json")])
def test_a_bad_tool_call_goes_back_as_an_error(bad):
    model, client = llm(resp([bad]), resp([text("ок")]))
    model.run_tools(ask(), tools.for_reader(Reader(), TODAY))
    result = client.calls[1]["input"][-1]
    assert result["call_id"] == "c1" and result["output"].startswith("error:")


def test_a_failed_query_does_not_end_the_answer():
    class Down(Reader):
        def get_period(self, start, end):
            raise RuntimeError("secret table name")
    model, client = llm(resp([call("c1", "period_totals", OCTOBER)]), resp([text("ок")]))
    assert model.run_tools(ask(), tools.for_reader(Down(), TODAY)).text == "ок"
    assert "secret table name" not in client.calls[1]["input"][-1]["output"]


def test_every_call_of_one_round_is_answered():
    model, client = llm(resp([call("c1", "period_totals", OCTOBER), call("c2", "daily_load", OCTOBER)]),
                        resp([text("ок")]))
    out = model.run_tools(ask(), tools.for_reader(Reader(), date(2026, 11, 28)))
    assert [i["call_id"] for i in client.calls[1]["input"] if isinstance(i, dict) and "call_id" in i] == ["c1", "c2"]
    assert out.tool_calls == 2


def test_after_the_last_round_tools_are_switched_off():
    rounds = [resp([call(f"c{i}", "period_totals", OCTOBER)]) for i in range(tools.MAX_ROUNDS)]
    model, client = llm(*rounds, resp([text("ок")]))
    out = model.run_tools(ask(), tools.for_reader(Reader(), TODAY))
    assert len(client.calls) == tools.MAX_ROUNDS + 1 and client.calls[-1]["tool_choice"] == "none"
    assert out.tool_calls == tools.MAX_ROUNDS


# ---- the key ----

def test_the_key_comes_from_the_environment_only_when_first_used(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    model = OpenAILLM()                                  # creating it needs no key
    with pytest.raises(KeyError):
        model.client                                     # noqa: B018
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-value")
    assert model.client.api_key == "sk-test-value"
