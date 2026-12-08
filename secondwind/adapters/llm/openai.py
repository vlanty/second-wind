"""`LLM` adapter for the OpenAI Responses API.

Nothing is stored at OpenAI (`store=False`): within a tool loop the model's own items, reasoning
included, are sent back with the tool results.
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable
from typing import Any

import openai

from secondwind.core.ports import LLMRequest, LLMResponse

logger = logging.getLogger(__name__)

# Tier -> OpenAI model.
TIER_MODELS = {
    "small": "gpt-6-luna",
    "medium": "gpt-6.2-sol",
    "large": "gpt-6.2-astra",
}

# USD per 1M tokens (input, output), OpenAI API standard list prices.
PRICES = {
    "gpt-6-luna": (0.10, 0.50),
    "gpt-6.1-terra": (1.00, 5.00),
    "gpt-6.2-sol": (2.00, 10.00),
    "gpt-6.2-astra": (8.00, 40.00),
}

# Prompt cache, as multiples of the input price: reads per model, writes with the 30-minute TTL.
CACHE_READ = {"gpt-6-luna": 0.10, "gpt-6.1-terra": 0.05, "gpt-6.2-sol": 0.05, "gpt-6.2-astra": 0.05}
CACHE_WRITE_30M = 1.25
# Explicit: only the places the core marks are written (the default would mark every request).
CACHE_OPTIONS = {"mode": "explicit", "ttl": "30m"}
BREAKPOINT = {"mode": "explicit"}


def cost_usd(model: str, input_tokens: int, output_tokens: int, cache_read: int = 0, cache_write: int = 0) -> float:
    """List-price cost of one call; 0 for a model missing from PRICES (tokens are still counted).
    `input_tokens` are the ones neither read from nor written to the cache."""
    for name, (p_in, p_out) in PRICES.items():
        if model.startswith(name):
            cached = cache_read * CACHE_READ.get(name, 0.1) + cache_write * CACHE_WRITE_30M
            return ((input_tokens + cached) * p_in + output_tokens * p_out) / 1_000_000
    return 0.0


def _own(model: str | None) -> str | None:
    """A model name set at deploy time, unless it names another vendor's model."""
    return None if model and model.startswith(("claude", "gemini-")) else model


class OpenAILLM:
    def __init__(self, api_key: str | None = None, client: Any = None) -> None:
        self._api_key = api_key
        self._client = client

    @property
    def client(self) -> Any:
        if self._client is None:
            self._client = openai.OpenAI(api_key=self._api_key or os.environ["OPENAI_API_KEY"])
        return self._client

    def complete(self, req: LLMRequest) -> LLMResponse:
        return _to_response(self._send(self._params(req)))

    def stream(self, req: LLMRequest, on_text: Callable[[str], None]) -> LLMResponse:
        return _to_response(self._send(self._params(req), on_text))

    def _send(self, params: dict, on_text: Callable[[str], None] | None = None) -> Any:
        """One request; streamed when on_text is given. Returns the SDK response."""
        if on_text is None:
            response = self.client.responses.create(**params)
        else:
            response = None
            for event in self.client.responses.create(**params, stream=True):
                if event.type == "response.output_text.delta":
                    on_text(event.delta)
                elif event.type in ("response.completed", "response.incomplete", "response.failed"):
                    response = event.response
                elif event.type == "error":
                    raise RuntimeError(f"OpenAI stream error: {event.code}")
            if response is None:
                raise RuntimeError("the OpenAI stream ended without an answer")
        if response.status not in ("completed", "incomplete"):
            code = getattr(response.error, "code", None)
            raise RuntimeError(f"OpenAI response {response.status}: {code}")
        return response

    def run_tools(self, req: LLMRequest, tools: list, on_text: Callable[[str], None] | None = None) -> LLMResponse:
        """The manual tool loop: the model's items go back unchanged (reasoning included), tool inputs
        are validated by the tools themselves, errors go back as results that start with "error:"."""
        from secondwind.core.tools import MAX_ROUNDS
        params = self._params(req)
        params["tools"] = [{"type": "function", "name": t.name, "description": t.description,
                            "parameters": t.schema, "strict": True} for t in tools]
        by_name = {t.name: t for t in tools}
        items = list(params["input"])
        parts: list[LLMResponse] = []
        calls_made = 0
        for round_ in range(MAX_ROUNDS + 1):
            extra = {"tool_choice": "none"} if round_ == MAX_ROUNDS else {}
            response = self._send({**params, **extra, "input": list(items)}, on_text)
            parts.append(_to_response(response))
            calls = [i for i in response.output if i.type == "function_call"]
            if not calls or response.status != "completed" or round_ == MAX_ROUNDS:
                break
            items.extend(response.output)
            items.extend({"type": "function_call_output", "call_id": c.call_id, "output": _run_tool(by_name, c)}
                         for c in calls)
            calls_made += len(calls)
            logger.info("tools round=%s calls=%s", round_ + 1, ",".join(c.name for c in calls))
        last = parts[-1]
        return LLMResponse(text=last.text, model=last.model, stop_reason=last.stop_reason, refused=last.refused,
                           refusal_details=last.refusal_details, tool_calls=calls_made,
                           input_tokens=sum(p.input_tokens for p in parts),
                           output_tokens=sum(p.output_tokens for p in parts),
                           cache_read_tokens=sum(p.cache_read_tokens for p in parts),
                           cache_write_tokens=sum(p.cache_write_tokens for p in parts),
                           cost_usd=sum(p.cost_usd for p in parts))

    def _params(self, req: LLMRequest) -> dict:
        items: list[dict] = []
        if req.system:       # a developer message, not `instructions`: only messages can be cached
            items.append({"role": "developer", "content": [_block(b.text, b.cache) for b in req.system]})
        items.extend(_messages(req))
        params: dict = dict(model=_own(req.model) or TIER_MODELS[req.tier], input=items,
                            max_output_tokens=req.max_tokens, store=False,
                            prompt_cache_options=dict(CACHE_OPTIONS))
        if req.effort:
            params["reasoning"] = {"effort": req.effort}
        if req.schema:
            params["text"] = {"format": {"type": "json_schema", "name": req.task or "answer",
                                         "schema": req.schema, "strict": True}}
        if req.timeout:
            params["timeout"] = req.timeout
        return params


def _block(text: str, cache: bool = False) -> dict:
    return {"type": "input_text", "text": text, **({"prompt_cache_breakpoint": dict(BREAKPOINT)} if cache else {})}


def _messages(req: LLMRequest) -> list[dict]:
    """The first user message split at cache_prefix, with a cache mark on the stable part."""
    if not req.cache_prefix or not req.messages or not isinstance(req.messages[0].get("content"), str):
        return list(req.messages)
    first, *rest = req.messages
    text = first["content"]
    blocks = [_block(text[:req.cache_prefix], cache=True)]
    if text[req.cache_prefix:]:
        blocks.append(_block(text[req.cache_prefix:]))
    return [{**first, "content": blocks}, *rest]


def _run_tool(by_name: dict, call: Any) -> str:
    from secondwind.core.tools import ToolError
    try:
        tool = by_name.get(call.name)
        if tool is None:
            raise ToolError(f"unknown tool {call.name}")
        try:
            args = json.loads(call.arguments)
        except ValueError:
            raise ToolError("the arguments are not JSON") from None
        return tool.run(args)
    except ToolError as e:
        return f"error: {e}"
    except Exception as e:  # noqa: BLE001 - a failed query must not end the answer
        logger.error("tool %s failed: %s", call.name, type(e).__name__)
        return "error: the data could not be read"


def _to_response(response: Any) -> LLMResponse:
    texts: list[str] = []
    refusals: list[str] = []
    for item in response.output:
        if item.type != "message":
            continue
        for part in item.content:
            if part.type == "output_text":
                texts.append(part.text)
            elif part.type == "refusal":
                refusals.append(part.refusal)
    reason = getattr(response.incomplete_details, "reason", None) if response.status == "incomplete" else None
    refused = bool(refusals) or reason == "content_filter"
    if refused:
        stop = "refusal"
    elif reason == "max_output_tokens":
        stop = "max_tokens"
    elif reason:
        stop = reason
    else:
        stop = "tool_use" if any(i.type == "function_call" for i in response.output) else "end_turn"
    u = response.usage
    details = getattr(u, "input_tokens_details", None)
    read = getattr(details, "cached_tokens", 0) or 0
    write = getattr(details, "cache_write_tokens", 0) or 0
    plain = max(0, u.input_tokens - read - write)        # OpenAI's input count includes the cached tokens
    return LLMResponse(text="\n".join(texts).strip(), model=response.model, input_tokens=plain,
                       output_tokens=u.output_tokens, cache_read_tokens=read, cache_write_tokens=write,
                       cost_usd=cost_usd(response.model, plain, u.output_tokens, read, write),
                       stop_reason=stop, refused=refused,
                       refusal_details=(refusals[0] if refusals else reason) if refused else None)
