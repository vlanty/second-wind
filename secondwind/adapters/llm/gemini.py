"""`LLM` adapter for Google Gemini (SDK google-genai, generateContent).

Two ways in, chosen by the environment:
- `GEMINI_API_KEY` set: the Gemini API with that key (a server install). Only a key of a project with
  billing may be used: on unpaid keys Google may use the data to improve its products.
- otherwise: Vertex AI in the install's project (`GCP_PROJECT`) under the bot's service account, in
  `GEMINI_LOCATION` (eu, us or global; Terraform derives it from the region). No key at all.

Nothing is stored at Google on our behalf: no explicit cache, no stored conversations. Gemini caches
long repeated prompts by itself (implicit cache), so the cache marks of the core are not needed here.
"""

from __future__ import annotations

import logging
import os
import threading
from collections.abc import Callable
from typing import Any

from google import genai
from google.genai import types as gt

from secondwind.core.ports import LLMRequest, LLMResponse

logger = logging.getLogger(__name__)

# Tier -> Gemini model.
TIER_MODELS = {
    "small": "gemini-3.5-flash-lite",
    "medium": "gemini-3.8-flash",
    "large": "gemini-4-carbon",
}

# USD per 1M tokens (input, output, cached input), the global list prices. Thinking is billed as output.
# gemini-3.8-flash: the price from 2027-01-01 (half of it until then), so the daily budget is never too low.
PRICES = {
    "gemini-3.5-flash-lite": (0.30, 2.50, 0.03),
    "gemini-3.1-flash-lite": (0.25, 1.50, 0.025),
    "gemini-3.8-flash": (1.50, 7.50, 0.15),
    "gemini-4-hydrogen": (1.50, 7.50, 0.075),
    "gemini-4-carbon": (4.00, 20.00, 0.20),
    "gemini-4-argon": (4.00, 20.00, 0.20),      # closed to new projects; Google sends old ones to carbon
    "gemini-4-neon": (3.00, 15.00, 0.15),
}
REGIONAL = 1.10            # Vertex AI in a multi-region (eu, us) costs 10% more than global
REGIONAL_LOCATIONS = ("eu", "us")

# The core's effort -> a thinking level that every model of TIER_MODELS accepts (MINIMAL is refused by some).
LEVELS = {"none": "LOW", "minimal": "LOW", "low": "LOW", "medium": "MEDIUM", "high": "HIGH", "xhigh": "HIGH",
          "max": "HIGH"}

# The SDK gives up at the first failure unless told otherwise. A busy model (429) or a passing server error
# is tried twice more, as the SDKs of the other vendors do by themselves.
RETRY = gt.HttpRetryOptions(attempts=3, initial_delay=1.0, max_delay=8.0)

# The answer was held back by Google's filters.
BLOCKED = {"SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII", "IMAGE_SAFETY", "IMAGE_PROHIBITED_CONTENT",
           "MODEL_ARMOR", "JAILBREAK"}


def cost_usd(model: str, input_tokens: int, output_tokens: int, cache_read: int = 0, cache_write: int = 0,
             regional: bool = False) -> float:
    """List-price cost of one call; 0 for a model missing from PRICES (tokens are still counted).
    The implicit cache is not paid for when written."""
    for name in sorted(PRICES, key=len, reverse=True):          # gemini-3.5-flash-lite before gemini-3.5-flash
        if model.startswith(name):
            p_in, p_out, p_read = PRICES[name]
            cost = (input_tokens * p_in + output_tokens * p_out + cache_read * p_read) / 1_000_000
            return cost * (REGIONAL if regional else 1.0)
    return 0.0


def _own(model: str | None) -> str | None:
    """A model name set at deploy time, if it is one of ours (an install may have two vendors)."""
    return model if model and model.startswith("gemini-") else None


class GeminiLLM:
    def __init__(self, client: Any = None, regional: bool | None = None) -> None:
        self._client = client
        self._regional = regional
        self._making = threading.Lock()

    @property
    def regional(self) -> bool:
        if self._regional is not None:
            return self._regional
        if os.environ.get("GEMINI_API_KEY", "").strip():
            return False
        return os.environ.get("GEMINI_LOCATION", "").strip() in REGIONAL_LOCATIONS

    @property
    def client(self) -> Any:
        # One client for all threads: a second one would be closed by the SDK when dropped, while in use.
        with self._making:
            if self._client is None:
                key = os.environ.get("GEMINI_API_KEY", "").strip()
                options = gt.HttpOptions(retry_options=RETRY)
                if key:
                    self._client = genai.Client(api_key=key, http_options=options)
                else:
                    self._client = genai.Client(enterprise=True, project=os.environ["GCP_PROJECT"],
                                                location=os.environ["GEMINI_LOCATION"], http_options=options)
            return self._client

    def complete(self, req: LLMRequest) -> LLMResponse:
        model, contents, config = self._params(req)
        return self._to_response(self._send(model, contents, config))

    def stream(self, req: LLMRequest, on_text: Callable[[str], None]) -> LLMResponse:
        model, contents, config = self._params(req)
        return self._to_response(self._send(model, contents, config, on_text))

    def _send(self, model: str, contents: list, config: gt.GenerateContentConfig,
              on_text: Callable[[str], None] | None = None) -> gt.GenerateContentResponse:
        """One request; streamed when on_text is given. Returns the whole answer as one response."""
        if on_text is None:
            return self.client.models.generate_content(model=model, contents=contents, config=config)
        parts: list[gt.Part] = []
        finish = last_model = usage = feedback = None
        for chunk in self.client.models.generate_content_stream(model=model, contents=contents, config=config):
            last_model = chunk.model_version or last_model
            usage = chunk.usage_metadata or usage
            feedback = chunk.prompt_feedback or feedback
            for cand in chunk.candidates or []:
                finish = cand.finish_reason or finish
                for part in (cand.content.parts if cand.content else None) or []:
                    if part.text and not part.thought:
                        on_text(part.text)
                    parts.append(part)
        candidates = ([gt.Candidate(content=gt.Content(role="model", parts=parts), finish_reason=finish)]
                      if parts or finish else None)
        return gt.GenerateContentResponse(candidates=candidates, model_version=last_model, usage_metadata=usage,
                                          prompt_feedback=feedback)

    def run_tools(self, req: LLMRequest, tools: list, on_text: Callable[[str], None] | None = None) -> LLMResponse:
        """The manual tool loop: the model's turn goes back unchanged (thought signatures included), tool
        inputs are validated by the tools themselves, errors go back as {"error": ...} results."""
        from secondwind.core.tools import MAX_ROUNDS
        model, contents, config = self._params(req)
        config.tools = [gt.Tool(function_declarations=[
            gt.FunctionDeclaration(name=t.name, description=t.description, parameters_json_schema=t.schema)
            for t in tools])]
        config.automatic_function_calling = gt.AutomaticFunctionCallingConfig(disable=True)
        by_name = {t.name: t for t in tools}
        contents = list(contents)
        parts: list[LLMResponse] = []
        calls_made = 0
        for round_ in range(MAX_ROUNDS + 1):
            this = config
            if round_ == MAX_ROUNDS:
                this = config.model_copy(update={"tool_config": gt.ToolConfig(
                    function_calling_config=gt.FunctionCallingConfig(mode=gt.FunctionCallingConfigMode.NONE))})
            response = self._send(model, list(contents), this, on_text)
            parts.append(self._to_response(response))
            turn = response.candidates[0].content if response.candidates else None
            calls = [p.function_call for p in (turn.parts if turn else None) or [] if p.function_call]
            if turn is None or not calls or parts[-1].refused or round_ == MAX_ROUNDS:
                break
            contents.append(turn)
            contents.append(gt.Content(role="user", parts=[
                gt.Part(function_response=gt.FunctionResponse(id=c.id, name=c.name, response=_run_tool(by_name, c)))
                for c in calls]))
            calls_made += len(calls)
            logger.info("tools round=%s calls=%s", round_ + 1, ",".join(c.name or "?" for c in calls))
        last = parts[-1]
        return LLMResponse(text=last.text, model=last.model, stop_reason=last.stop_reason, refused=last.refused,
                           refusal_details=last.refusal_details, tool_calls=calls_made,
                           input_tokens=sum(p.input_tokens for p in parts),
                           output_tokens=sum(p.output_tokens for p in parts),
                           cache_read_tokens=sum(p.cache_read_tokens for p in parts),
                           cache_write_tokens=sum(p.cache_write_tokens for p in parts),
                           cost_usd=sum(p.cost_usd for p in parts))

    def _params(self, req: LLMRequest) -> tuple[str, list[gt.Content], gt.GenerateContentConfig]:
        config = gt.GenerateContentConfig(max_output_tokens=req.max_tokens)
        if req.system:
            config.system_instruction = gt.Content(role="user", parts=[gt.Part(text=b.text) for b in req.system])
        if req.effort:
            config.thinking_config = gt.ThinkingConfig(thinking_level=gt.ThinkingLevel(LEVELS.get(req.effort, "MEDIUM")))
        if req.schema:
            config.response_mime_type = "application/json"
            config.response_json_schema = req.schema
        if req.timeout:
            config.http_options = gt.HttpOptions(timeout=int(req.timeout * 1000))      # milliseconds
        contents = [gt.Content(role="model" if m["role"] == "assistant" else "user",
                               parts=[gt.Part(text=m["content"])]) for m in req.messages]
        return _own(req.model) or TIER_MODELS[req.tier], contents, config

    def _to_response(self, response: gt.GenerateContentResponse) -> LLMResponse:
        model = response.model_version or ""
        u = response.usage_metadata or gt.GenerateContentResponseUsageMetadata()
        read = u.cached_content_token_count or 0
        plain = max(0, (u.prompt_token_count or 0) - read) + (u.tool_use_prompt_token_count or 0)
        output = (u.candidates_token_count or 0) + (u.thoughts_token_count or 0)
        cost = cost_usd(model, plain, output, read, regional=self.regional)
        block = response.prompt_feedback.block_reason if response.prompt_feedback else None
        cand = response.candidates[0] if response.candidates else None
        if block or cand is None:
            if not block:
                raise RuntimeError("Gemini returned no answer")
            return LLMResponse(text="", model=model, input_tokens=plain, output_tokens=output, cache_read_tokens=read,
                               cost_usd=cost, stop_reason="refusal", refused=True, refusal_details=_name(block))
        finish = _name(cand.finish_reason)
        parts = (cand.content.parts if cand.content else None) or []
        text = "".join(p.text or "" for p in parts if not p.thought).strip()
        refused = finish in BLOCKED
        if refused:
            stop = "refusal"
        elif finish == "MAX_TOKENS":
            stop = "max_tokens"
        elif any(p.function_call for p in parts):
            stop = "tool_use"
        elif finish is None or finish in ("STOP", "FINISH_REASON_UNSPECIFIED"):
            stop = "end_turn"
        else:
            stop = finish.lower()
        return LLMResponse(text=text, model=model, input_tokens=plain, output_tokens=output, cache_read_tokens=read,
                           cost_usd=cost, stop_reason=stop, refused=refused, refusal_details=finish if refused else None)


def _name(value: Any) -> str | None:
    """An SDK enum or a plain string, as its name."""
    if value is None:
        return None
    return getattr(value, "name", None) or str(value)


def _run_tool(by_name: dict, call: gt.FunctionCall) -> dict:
    from secondwind.core.tools import ToolError
    try:
        tool = by_name.get(call.name)
        if tool is None:
            raise ToolError(f"unknown tool {call.name}")
        return {"result": tool.run(dict(call.args or {}))}
    except ToolError as e:
        return {"error": str(e)}
    except Exception as e:  # noqa: BLE001 - a failed query must not end the answer
        logger.error("tool %s failed: %s", call.name, type(e).__name__)
        return {"error": "the data could not be read"}
