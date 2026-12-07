"""The AI vendors behind the `LLM` port. Which ones an installation uses is set at deploy time
(`LLM_VENDORS`, the first one answers)."""

from __future__ import annotations

from secondwind.core.ports import LLM

VENDORS = ("claude", "openai", "gemini")
DEFAULT_VENDOR = "claude"


def make_llm(vendor: str = DEFAULT_VENDOR) -> LLM:
    """The adapter of one vendor; its SDK is imported only when it is chosen."""
    if vendor == "claude":
        from secondwind.adapters.llm.claude import ClaudeLLM
        return ClaudeLLM()
    if vendor == "openai":
        from secondwind.adapters.llm.openai import OpenAILLM
        return OpenAILLM()
    if vendor == "gemini":
        from secondwind.adapters.llm.gemini import GeminiLLM
        return GeminiLLM()
    raise ValueError(f"unknown AI vendor {vendor!r} (known: {', '.join(VENDORS)})")


def vendor_list(raw: str) -> list[str]:
    """`"openai, claude"` -> ["openai", "claude"]; empty means the default."""
    return [v.strip() for v in raw.split(",") if v.strip()] or [DEFAULT_VENDOR]
