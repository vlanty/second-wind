"""`LLM` adapter for the Anthropic API (Claude)."""

from __future__ import annotations

import logging
import os
from typing import Any

import anthropic

from secondwind.core.ports import LLMRequest, LLMResponse

logger = logging.getLogger(__name__)

# Tier -> Claude model.
TIER_MODELS = {
    "small": "claude-haiku-5-5",
    "medium": "claude-sonnet-5-5",
    "large": "claude-opus-5-5",
}

# USD per 1M tokens (input, output), Anthropic API list prices.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}

# Models that accept the server-side refusal fallback (`fallbacks: "default"`).
_FALLBACK_PREFIXES = ("claude-sonnet-5-5", "claude-opus-5", "claude-fable-5")


def supports_fallback(model: str) -> bool:
    return model.startswith(_FALLBACK_PREFIXES)


# Prompt cache, as multiples of the input price: reads per model, writes with the 1-hour TTL.
CACHE_READ = {"claude-haiku-5-5": 0.10, "claude-sonnet-5-5": 0.05, "claude-opus-5-5": 0.05}
CACHE_WRITE_1H = 2.0
CACHE_TTL = "1h"


def cost_usd(model: str, input_tokens: int, output_tokens: int, cache_read: int = 0, cache_write: int = 0) -> float:
    """List-price cost of one call; 0 for a model missing from PRICES (tokens are still counted)."""
    for name, (p_in, p_out) in PRICES.items():
        if model.startswith(name):
            cached = cache_read * CACHE_READ.get(name, 0.1) + cache_write * CACHE_WRITE_1H
            return ((input_tokens + cached) * p_in + output_tokens * p_out) / 1_000_000
    return 0.0


class ClaudeLLM:
    def __init__(self, api_key: str | None = None, client: anthropic.Anthropic | None = None) -> None:
        self._api_key = api_key
        self._client = client

    @property
    def client(self) -> anthropic.Anthropic:
        if self._client is None:
            self._client = anthropic.Anthropic(api_key=self._api_key or os.environ["ANTHROPIC_API_KEY"])
        return self._client

    def complete(self, req: LLMRequest) -> LLMResponse:
        model, params = self._params(req)
        return _to_response(self._send(model, params))

    def stream(self, req: LLMRequest, on_text) -> LLMResponse:
        model, params = self._params(req)
        return _to_response(self._send(model, params, on_text))

    def _send(self, model: str, params: dict, on_text=None):
        """One request; streamed when on_text is given. Returns the SDK message."""
        if on_text is None:
            if supports_fallback(model):
                return self.client.beta.messages.create(betas=FALLBACK_BETAS, fallbacks="default", **params)
            return self.client.messages.create(**params)
        ctx: Any
        if supports_fallback(model):
            ctx = self.client.beta.messages.stream(betas=FALLBACK_BETAS, fallbacks="default", **params)
        else:
            ctx = self.client.messages.stream(**params)
        with ctx as s:
            for text in s.text_stream:
                on_text(text)
            return s.get_final_message()

    def run_tools(self, req: LLMRequest, tools: list, on_text=None) -> LLMResponse:
        """The manual tool loop: each assistant turn goes back unchanged (thinking blocks included),
        tool inputs are validated by the tools themselves, errors go back as error results."""
        from secondwind.core.tools import MAX_ROUNDS, ToolError
        model, params = self._params(req)
        by_name = {t.name: t for t in tools}
        params["tools"] = [{"name": t.name, "description": t.description, "input_schema": t.schema, "strict": True}
                           for t in tools]
        messages = list(params["messages"])
        parts: list[LLMResponse] = []
        calls_made = 0
        for round_ in range(MAX_ROUNDS + 1):
            extra = {"tool_choice": {"type": "none"}} if round_ == MAX_ROUNDS else {}
            response = self._send(model, {**params, **extra, "messages": list(messages)}, on_text)
            parts.append(_to_response(response))
            calls = [b for b in response.content if b.type == "tool_use"]
            if response.stop_reason != "tool_use" or not calls or round_ == MAX_ROUNDS:
                break
            messages.append({"role": "assistant", "content": response.content})
            results = []
            for c in calls:
                tool, error = by_name.get(c.name), False
                try:
                    if tool is None:
                        raise ToolError(f"unknown tool {c.name}")
                    content = tool.run(dict(c.input))
                except ToolError as e:
                    content, error = str(e), True
                except Exception as e:  # noqa: BLE001 - a failed query must not end the answer
                    logger.error("tool %s failed: %s", c.name, type(e).__name__)
                    content, error = "the data could not be read", True
                results.append({"type": "tool_result", "tool_use_id": c.id, "content": content,
                                **({"is_error": True} if error else {})})
            calls_made += len(calls)
            logger.info("tools round=%s calls=%s", round_ + 1, ",".join(c.name for c in calls))
            messages.append({"role": "user", "content": results})
        last = parts[-1]
        return LLMResponse(text=last.text, model=last.model, stop_reason=last.stop_reason, refused=last.refused,
                           refusal_details=last.refusal_details, tool_calls=calls_made,
                           input_tokens=sum(p.input_tokens for p in parts),
                           output_tokens=sum(p.output_tokens for p in parts),
                           cache_read_tokens=sum(p.cache_read_tokens for p in parts),
                           cache_write_tokens=sum(p.cache_write_tokens for p in parts),
                           cost_usd=sum(p.cost_usd for p in parts))

    def _params(self, req: LLMRequest) -> tuple[str, dict]:
        # A deploy-time model name of another vendor (the installation has two) is not ours to use.
        pinned = None if req.model and req.model.startswith(("gpt-", "gemini-")) else req.model
        model = pinned or TIER_MODELS[req.tier]
        params: dict = dict(model=model, max_tokens=req.max_tokens, messages=_messages(req))
        output_config: dict = {}
        if req.effort:
            output_config["effort"] = req.effort
        if req.schema:
            output_config["format"] = {"type": "json_schema", "schema": req.schema}
        if output_config:
            params["output_config"] = output_config
        if req.timeout:
            params["timeout"] = req.timeout
        if req.system:
            params["system"] = [{"type": "text", "text": b.text,
                                 **({"cache_control": {"type": "ephemeral"}} if b.cache else {})}
                                for b in req.system]
        return model, params


FALLBACK_BETAS = ["server-side-fallback-2026-07-01"]


def _messages(req: LLMRequest) -> list[dict]:
    """The first user message split at cache_prefix, with a cache mark on the stable part."""
    if not req.cache_prefix or not req.messages or not isinstance(req.messages[0].get("content"), str):
        return req.messages
    first, *rest = req.messages
    text = first["content"]
    blocks = [{"type": "text", "text": text[:req.cache_prefix], "cache_control": {"type": "ephemeral", "ttl": CACHE_TTL}}]
    if text[req.cache_prefix:]:
        blocks.append({"type": "text", "text": text[req.cache_prefix:]})
    return [{**first, "content": blocks}, *rest]


def _to_response(response) -> LLMResponse:
    text = "\n".join(b.text for b in response.content if b.type == "text").strip()
    u = response.usage
    read = getattr(u, "cache_read_input_tokens", 0) or 0
    write = getattr(u, "cache_creation_input_tokens", 0) or 0
    return LLMResponse(text=text, model=response.model, input_tokens=u.input_tokens,
                       output_tokens=u.output_tokens, cache_read_tokens=read, cache_write_tokens=write,
                       cost_usd=cost_usd(response.model, u.input_tokens, u.output_tokens, read, write),
                       stop_reason=response.stop_reason, refused=response.stop_reason == "refusal",
                       refusal_details=getattr(response, "stop_details", None))
