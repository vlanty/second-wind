"""`LLM` adapter for Google Gemini (SDK google-genai, generateContent, nothing stored by the vendor).
Two ways in: Vertex AI under the bot's service account in Google Cloud, or a Gemini API key elsewhere.
Written before the code."""

import json

import pytest
from google.genai import types as gt

from secondwind.adapters.llm import gemini as gemini_module
from secondwind.adapters.llm.claude import ClaudeLLM
from secondwind.adapters.llm.gemini import TIER_MODELS, GeminiLLM, cost_usd
from secondwind.adapters.llm.openai import OpenAILLM
from secondwind.core import assistant, scope, tools
from secondwind.core.ports import Block, LLMRequest
from test_assistant import FakeClient as ClaudeClient
from test_openai_adapter import Client as OpenAIClient
from test_openai_adapter import resp as openai_resp
from test_openai_adapter import text as openai_text
from test_tools import TODAY, Reader

LITE, FLASH, CARBON = "gemini-3.5-flash-lite", "gemini-3.8-flash", "gemini-4-carbon"
OCTOBER = {"start": "2026-10-01", "end": "2026-10-31"}


# ---- fakes: real SDK types, a pretend client ----

def usage(prompt=1000, out=100, cached=0, thoughts=0, tool_prompt=0):
    return gt.GenerateContentResponseUsageMetadata(
        prompt_token_count=prompt, candidates_token_count=out, cached_content_token_count=cached or None,
        thoughts_token_count=thoughts or None, tool_use_prompt_token_count=tool_prompt or None)


def part_text(t, thought=False, signature=None):
    return gt.Part(text=t, thought=thought or None, thought_signature=signature)


def part_call(call_id, name, args, signature=None):
    return gt.Part(function_call=gt.FunctionCall(id=call_id, name=name, args=args), thought_signature=signature)


def resp(parts=(), finish="STOP", model=FLASH, use=None, block=None, candidates=True):
    cands = [gt.Candidate(content=gt.Content(role="model", parts=list(parts)), finish_reason=finish)] if candidates else []
    feedback = gt.GenerateContentResponsePromptFeedback(block_reason=block) if block else None
    return gt.GenerateContentResponse(candidates=cands or None, model_version=model, usage_metadata=use or usage(),
                                      prompt_feedback=feedback)


def chunks(r: gt.GenerateContentResponse):
    """A response as the stream sends it: every part in its own chunk, usage in the last one."""
    parts = r.candidates[0].content.parts if r.candidates else []
    pieces = []
    for p in parts:
        if p.text and not p.thought and len(p.text) > 2:
            pieces += [gt.Part(text=p.text[:2]), gt.Part(text=p.text[2:], thought_signature=p.thought_signature)]
        else:
            pieces.append(p)
    out = [gt.GenerateContentResponse(candidates=[gt.Candidate(content=gt.Content(role="model", parts=[p]))],
                                      model_version=r.model_version) for p in pieces]
    last = r.candidates[0].finish_reason if r.candidates else None
    out.append(gt.GenerateContentResponse(
        candidates=[gt.Candidate(content=gt.Content(role="model", parts=[]), finish_reason=last)] if r.candidates else None,
        model_version=r.model_version, usage_metadata=r.usage_metadata, prompt_feedback=r.prompt_feedback))
    return out


class Models:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []

    def _take(self, model, contents, config, stream):
        self.calls.append({"model": model, "contents": [gt.Content.model_validate(c) for c in contents],
                           "config": gt.GenerateContentConfig.model_validate(config), "stream": stream})
        return self.responses[len(self.calls) - 1]

    def generate_content(self, *, model, contents, config=None):
        return self._take(model, contents, config, False)

    def generate_content_stream(self, *, model, contents, config=None):
        return iter(chunks(self._take(model, contents, config, True)))


class Client:
    def __init__(self, *responses):
        self.models = Models(responses)


def llm(*responses, regional=False):
    client = Client(*responses)
    return GeminiLLM(client=client, regional=regional), client.models


def ask(question="как я?", **kw):
    return assistant.build_request(assistant.ASK_PROMPT, "DATA", "chat", "ru", question=question, **kw)


def text_of(content: gt.Content) -> str:
    return "".join(p.text or "" for p in content.parts or [])


# ---- the request ----

def test_each_tier_has_its_model():
    assert TIER_MODELS == {"small": LITE, "medium": FLASH, "large": CARBON}


def test_request_body_and_answer(monkeypatch):
    monkeypatch.delenv("MODEL_CHAT", raising=False)
    model, calls = llm(resp([part_text("thinking", thought=True), part_text(" ok ")]))
    out = model.complete(ask())
    (call,) = calls.calls
    cfg = call["config"]
    assert call["model"] == FLASH and call["stream"] is False
    assert cfg.max_output_tokens == 3000 and cfg.thinking_config.thinking_level == gt.ThinkingLevel.LOW
    assert "in Russian" in text_of(cfg.system_instruction)
    (user,) = call["contents"]
    assert user.role == "user" and "как я?" in text_of(user)
    assert out.text == "ok" and out.model == FLASH and out.stop_reason == "end_turn" and not out.refused


def test_nothing_is_set_that_these_models_ignore_or_store():
    model, calls = llm(resp([part_text("ok")]))
    model.complete(ask())
    cfg = calls.calls[0]["config"]
    assert cfg.temperature is None and cfg.top_p is None and cfg.top_k is None     # ignored, later an error
    assert cfg.cached_content is None                    # no explicit cache: it would be stored at Google
    assert cfg.response_mime_type is None and cfg.response_json_schema is None and cfg.http_options is None


def test_earlier_answers_go_back_as_the_models_turns():
    model, calls = llm(resp([part_text("ok")]))
    model.complete(LLMRequest(tier="small", messages=[{"role": "user", "content": "a"},
                                                       {"role": "assistant", "content": "b"},
                                                       {"role": "user", "content": "c"}]))
    assert [(c.role, text_of(c)) for c in calls.calls[0]["contents"]] == [("user", "a"), ("model", "b"), ("user", "c")]


def test_the_whole_question_is_sent_the_cache_marks_change_nothing():
    """Gemini caches by itself (implicit cache): the split the core marks for Claude is joined back."""
    model, calls = llm(resp([part_text("ok")]))
    req = ask()
    model.complete(req)
    assert text_of(calls.calls[0]["contents"][0]) == req.messages[0]["content"]
    model2, calls2 = llm(resp([part_text("ok")]))
    model2.complete(LLMRequest(tier="small", system=[Block("A", cache=True), Block("B")],
                               messages=[{"role": "user", "content": "q"}]))
    assert "A" in text_of(calls2.calls[0]["config"].system_instruction)
    assert "B" in text_of(calls2.calls[0]["config"].system_instruction)


@pytest.mark.parametrize("effort, level", [("low", "LOW"), ("medium", "MEDIUM"), ("high", "HIGH"),
                                           ("xhigh", "HIGH"), ("max", "HIGH"), ("minimal", "LOW"), ("none", "LOW")])
def test_effort_becomes_a_thinking_level_every_model_accepts(effort, level):
    model, calls = llm(resp([part_text("ok")]))
    model.complete(LLMRequest(tier="large", effort=effort, messages=[{"role": "user", "content": "q"}]))
    assert calls.calls[0]["config"].thinking_config.thinking_level == gt.ThinkingLevel(level)


def test_no_effort_leaves_the_models_default():
    model, calls = llm(resp([part_text("ok")]))
    model.complete(LLMRequest(tier="small", messages=[{"role": "user", "content": "q"}]))
    assert calls.calls[0]["config"].thinking_config is None


def test_the_classifier_gets_a_json_schema_and_a_time_limit(monkeypatch):
    monkeypatch.delenv("MODEL_CLASSIFY", raising=False)
    model, calls = llm(resp([part_text('{"label": "training"}')], model=LITE))
    assert scope.classify(model, "hi").label == "training"
    call = calls.calls[0]
    cfg = call["config"]
    assert call["model"] == LITE and cfg.response_mime_type == "application/json"
    assert cfg.response_json_schema == scope.SCHEMA
    assert cfg.http_options.timeout == int(scope.TIMEOUT_S * 1000)       # milliseconds


# ---- a model name of another vendor ----

def test_an_override_for_another_vendor_is_ignored_by_gemini():
    model, calls = llm(*[resp([part_text("ok")])] * 3)
    req = LLMRequest(tier="medium", model="claude-opus-5-5", messages=[{"role": "user", "content": "q"}])
    model.complete(req)
    req.model = "gpt-6.2-sol"
    model.complete(req)
    req.model = "gemini-4-hydrogen"
    model.complete(req)
    assert [c["model"] for c in calls.calls] == [FLASH, FLASH, "gemini-4-hydrogen"]


def test_an_override_for_gemini_is_ignored_by_claude_and_openai():
    req = LLMRequest(tier="medium", model=CARBON, messages=[{"role": "user", "content": "q"}])
    claude = ClaudeClient()
    ClaudeLLM(client=claude).complete(req)
    assert claude.calls[0]["model"] == "claude-sonnet-5-5"
    openai = OpenAIClient(openai_resp([openai_text("ok")]))
    OpenAILLM(client=openai).complete(req)
    assert openai.calls[0]["model"] == "gpt-6.2-sol"


# ---- tokens and money ----

@pytest.mark.parametrize("name, p_in, p_out, p_read", [
    (LITE, 0.30, 2.50, 0.03), (FLASH, 1.50, 7.50, 0.15), (CARBON, 4.00, 20.00, 0.20)])
def test_list_prices(name, p_in, p_out, p_read):
    million = 1_000_000
    assert cost_usd(name, million, 0) == pytest.approx(p_in)
    assert cost_usd(name, 0, million) == pytest.approx(p_out)
    assert cost_usd(name, 0, 0, cache_read=million) == pytest.approx(p_read)
    assert cost_usd(name, 0, 0, cache_write=million) == 0       # the implicit cache costs nothing to write
    assert cost_usd(name, million, million, regional=True) == pytest.approx((p_in + p_out) * 1.10)


def test_a_dated_model_name_has_its_models_price_and_lite_is_not_flash():
    assert cost_usd(f"{FLASH}-001", 1_000_000, 0) == pytest.approx(1.50)
    assert cost_usd(f"{LITE}-preview", 1_000_000, 0) == pytest.approx(0.30)


def test_an_unknown_model_costs_nothing_but_is_counted():
    model, _ = llm(resp([part_text("ok")], model="gemini-99"))
    out = model.complete(ask())
    assert out.cost_usd == 0.0 and out.input_tokens == 1000


def test_cached_thinking_and_tool_tokens_are_counted_apart():
    model, _ = llm(resp([part_text("ok")], use=usage(10_000, 100, cached=6_000, thoughts=50, tool_prompt=500)))
    out = model.complete(ask())
    assert (out.input_tokens, out.cache_read_tokens, out.cache_write_tokens, out.output_tokens) == (4500, 6000, 0, 150)
    assert out.cost_usd == pytest.approx((4500 * 1.50 + 6000 * 0.15 + 150 * 7.50) / 1_000_000)


def test_vertex_in_a_region_costs_ten_percent_more():
    plain, _ = llm(resp([part_text("ok")]))
    regional, _ = llm(resp([part_text("ok")]), regional=True)
    assert regional.complete(ask()).cost_usd == pytest.approx(plain.complete(ask()).cost_usd * 1.10)


# ---- refusals and cut answers ----

@pytest.mark.parametrize("response", [
    resp(candidates=False, block="PROHIBITED_CONTENT"),
    resp(candidates=False, block="SAFETY"),
    resp([], finish="SAFETY"),
    resp([], finish="PROHIBITED_CONTENT"),
    resp([], finish="BLOCKLIST"),
    resp([], finish="SPII")])
def test_a_block_is_a_refusal(response):
    model, _ = llm(response)
    with pytest.raises(assistant.Refused):
        assistant.analyze(model, assistant.COACH_PROMPT, "DATA", "analysis", "en")


def test_a_cut_answer_says_max_tokens():
    model, _ = llm(resp([part_text("half")], finish="MAX_TOKENS"))
    out = model.complete(ask())
    assert out.stop_reason == "max_tokens" and out.text == "half" and not out.refused


def test_no_answer_and_no_block_is_an_error():
    model, _ = llm(resp(candidates=False))
    with pytest.raises(Exception):  # noqa: B017 - any error: the bot answers "try later"
        model.complete(ask())


# ---- streaming ----

def test_streaming_passes_each_piece_but_no_thoughts_and_returns_the_whole_answer():
    model, calls = llm(resp([part_text("hidden", thought=True), part_text("SCOPE: yes\nпривет")]))
    pieces = []
    out = model.stream(ask(), pieces.append)
    assert calls.calls[0]["stream"] is True
    assert "".join(pieces) == out.text == "SCOPE: yes\nпривет" and len(pieces) == 2 and "hidden" not in out.text
    assert out.input_tokens == 1000 and out.stop_reason == "end_turn"


def test_a_stream_that_is_blocked_is_a_refusal():
    model, _ = llm(resp(candidates=False, block="PROHIBITED_CONTENT"))
    out = model.stream(ask(), lambda _t: None)
    assert out.refused and out.stop_reason == "refusal"


# ---- tools ----

def test_the_loop_runs_a_tool_and_returns_the_final_answer():
    first = resp([part_text("plan", thought=True, signature=b"sig-1"),
                  part_call("c1", "period_totals", OCTOBER, signature=b"sig-2")])
    model, calls = llm(first, resp([part_text("SCOPE: yes\nВ октябре 16 км.")]))
    out = model.run_tools(ask("сколько в октябре?"), tools.for_reader(Reader(), TODAY))
    assert out.text == "SCOPE: yes\nВ октябре 16 км." and out.tool_calls == 1 and out.stop_reason == "end_turn"
    assert out.input_tokens == 2000 and out.output_tokens == 200
    one, two = calls.calls
    assert two["contents"][:len(one["contents"])] == one["contents"]
    returned, result = two["contents"][len(one["contents"]):]
    assert returned == first.candidates[0].content           # thoughts and signatures go back unchanged
    (answer,) = result.parts
    assert result.role != "model" and answer.function_response.id == "c1"
    assert answer.function_response.name == "period_totals" and "16.0" in json.dumps(answer.function_response.response)
    cfg = one["config"]
    (tool,) = cfg.tools
    declared = {d.name: d for d in tool.function_declarations}
    assert set(declared) == {"daily_health", "workouts", "period_totals", "daily_load", "sport_stats"}
    assert all(d.description and d.parameters_json_schema for d in declared.values())
    assert cfg.automatic_function_calling.disable is True       # the SDK must not run anything by itself
    assert cfg.tool_config is None or cfg.tool_config.function_calling_config.mode != gt.FunctionCallingConfigMode.NONE


def test_the_loop_also_streams_and_keeps_the_streamed_parts():
    first = resp([part_call("c1", "period_totals", OCTOBER, signature=b"sig")])
    model, calls = llm(first, resp([part_text("SCOPE: yes\nок")]))
    pieces = []
    out = model.run_tools(ask(), tools.for_reader(Reader(), TODAY), pieces.append)
    assert "".join(pieces) == out.text and out.tool_calls == 1
    returned = calls.calls[1]["contents"][-2]
    assert returned.role == "model" and returned.parts[0].thought_signature == b"sig"


@pytest.mark.parametrize("bad", [
    part_call("c1", "daily_health", {"start": "2026-01-01", "end": "2026-11-28"}),
    part_call("c1", "drop_tables", {})])
def test_a_bad_tool_call_goes_back_as_an_error(bad):
    model, calls = llm(resp([bad]), resp([part_text("ок")]))
    model.run_tools(ask(), tools.for_reader(Reader(), TODAY))
    (answer,) = calls.calls[1]["contents"][-1].parts
    assert answer.function_response.id == "c1" and "error" in answer.function_response.response


def test_a_failed_query_does_not_end_the_answer():
    class Down(Reader):
        def get_period(self, start, end):
            raise RuntimeError("secret table name")
    model, calls = llm(resp([part_call("c1", "period_totals", OCTOBER)]), resp([part_text("ок")]))
    assert model.run_tools(ask(), tools.for_reader(Down(), TODAY)).text == "ок"
    assert "secret table name" not in json.dumps(calls.calls[1]["contents"][-1].parts[0].function_response.response)


def test_every_call_of_one_round_is_answered_in_order():
    model, calls = llm(resp([part_call("c1", "period_totals", OCTOBER), part_call("c2", "daily_load", OCTOBER)]),
                       resp([part_text("ок")]))
    out = model.run_tools(ask(), tools.for_reader(Reader(), TODAY))
    assert [p.function_response.id for p in calls.calls[1]["contents"][-1].parts] == ["c1", "c2"]
    assert out.tool_calls == 2


def test_after_the_last_round_tools_are_switched_off():
    rounds = [resp([part_call(f"c{i}", "period_totals", OCTOBER)]) for i in range(tools.MAX_ROUNDS)]
    model, calls = llm(*rounds, resp([part_text("ок")]))
    out = model.run_tools(ask(), tools.for_reader(Reader(), TODAY))
    assert len(calls.calls) == tools.MAX_ROUNDS + 1
    assert calls.calls[-1]["config"].tool_config.function_calling_config.mode == gt.FunctionCallingConfigMode.NONE
    assert out.tool_calls == tools.MAX_ROUNDS


# ---- the way in: Vertex AI in Google Cloud, a key elsewhere ----

class Recorder:
    def __init__(self, **kw):
        self.kw = kw


@pytest.fixture
def made(monkeypatch):
    monkeypatch.setattr(gemini_module.genai, "Client", Recorder)
    for name in ("GEMINI_API_KEY", "GEMINI_LOCATION", "GCP_PROJECT", "GOOGLE_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_a_key_uses_the_gemini_api(made):
    made.setenv("GEMINI_API_KEY", "AIza-test-value")
    made.setenv("GCP_PROJECT", "p")                            # a key wins even in Google Cloud
    client = GeminiLLM().client
    assert client.kw.get("api_key") == "AIza-test-value" and not client.kw.get("enterprise")
    assert GeminiLLM().regional is False


@pytest.mark.parametrize("location, regional", [("eu", True), ("us", True), ("global", False)])
def test_without_a_key_it_is_vertex_ai_in_the_installs_project(made, location, regional):
    made.setenv("GCP_PROJECT", "my-project")
    made.setenv("GEMINI_LOCATION", location)
    client = GeminiLLM().client
    assert client.kw.get("enterprise") is True and "api_key" not in client.kw
    assert client.kw["project"] == "my-project" and client.kw["location"] == location
    assert GeminiLLM().regional is regional


def test_creating_it_needs_nothing_and_the_first_use_names_what_is_missing(made):
    model = GeminiLLM()                                        # creating it needs no key
    with pytest.raises(KeyError):
        model.client                                          # noqa: B018


# ---- found on the real Google, 2026-12-23 ----

def test_first_calls_at_the_same_time_share_one_client(monkeypatch):
    """A client made twice is closed by the SDK when dropped, in the middle of the other thread's call."""
    import time
    from concurrent.futures import ThreadPoolExecutor
    made = []

    def slow_client(**kwargs):
        time.sleep(0.05)
        made.append(object())
        return made[-1]

    monkeypatch.setenv("GEMINI_API_KEY", "made-up")
    monkeypatch.setattr(gemini_module.genai, "Client", slow_client)
    llm = GeminiLLM()
    with ThreadPoolExecutor(4) as pool:
        seen = list(pool.map(lambda _: llm.client, range(4)))
    assert len(made) == 1 and all(c is made[0] for c in seen)


@pytest.mark.parametrize("access", ["key", "vertex"])
@pytest.mark.parametrize("timeout", [None, 5.0])
@pytest.mark.parametrize("status, calls", [(429, 3), (503, 3), (400, 1)])
def test_a_passing_failure_is_tried_again(monkeypatch, access, timeout, status, calls):
    """The SDK does not retry unless told to; the SDKs of Claude and OpenAI try twice more by themselves."""
    from google.auth.credentials import AnonymousCredentials
    from google.genai import _api_client, errors
    if access == "key":
        monkeypatch.setenv("GEMINI_API_KEY", "made-up")
    else:
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        monkeypatch.setenv("GCP_PROJECT", "p")
        monkeypatch.setenv("GEMINI_LOCATION", "eu")
        monkeypatch.setattr("google.auth.default", lambda *a, **k: (AnonymousCredentials(), "p"))
    made = []

    def fail(self, *args, **kwargs):
        made.append(1)
        raise errors.APIError(status, {"error": {"code": status, "message": "no", "status": "X"}})

    monkeypatch.setattr(_api_client.BaseApiClient, "_request_once", fail)
    monkeypatch.setattr("tenacity.nap.time.sleep", lambda s: None)
    with pytest.raises(errors.APIError):
        GeminiLLM().complete(LLMRequest(tier="small", messages=[{"role": "user", "content": "hi"}], timeout=timeout))
    assert len(made) == calls
