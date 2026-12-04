"""LLM back-ends.

AnthropicLLM talks to the Claude Messages API (tool use).
ScriptedLLM replays canned responses and exists only to test the harness
without network access or an API key; it does not reason about anything.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

DEFAULT_MODEL = os.environ.get("RTLAGENT_MODEL", "claude-sonnet-5-5")

# USD per million tokens (input, output); used only for a rough cost estimate.
PRICES = {
    "claude-fable-5-2": (8.0, 40.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
}


@dataclass
class LLMResponse:
    blocks: list[dict]                 # normalised content blocks (dicts)
    raw_content: object                # what must be appended to the history verbatim
    stop_reason: str
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass
class Usage:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0

    def add(self, r: LLMResponse) -> None:
        self.calls += 1
        self.input_tokens += r.input_tokens
        self.output_tokens += r.output_tokens

    def cost_usd(self, model: str) -> float | None:
        price = PRICES.get(model)
        if not price:
            return None
        return (self.input_tokens * price[0] + self.output_tokens * price[1]) / 1e6


def _to_dict(block) -> dict:
    if isinstance(block, dict):
        return block
    if hasattr(block, "model_dump"):
        return block.model_dump()
    return dict(block)


class AnthropicLLM:
    def __init__(self, model: str | None = None, max_tokens: int = 16000):
        try:
            import anthropic
        except ImportError as exc:      # pragma: no cover
            raise SystemExit("The 'anthropic' package is required: pip install -r requirements.txt") from exc
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise SystemExit("ANTHROPIC_API_KEY is not set. Export your key first "
                             "(never commit it to the repository).")
        self.model = model or DEFAULT_MODEL
        self.max_tokens = max_tokens
        self.client = anthropic.Anthropic(max_retries=5, timeout=600.0)

    def chat(self, system: str, messages: list[dict], tools: list[dict]) -> LLMResponse:
        kwargs = dict(model=self.model, max_tokens=self.max_tokens, system=system, messages=messages)
        if tools:
            kwargs["tools"] = tools
        resp = self.client.messages.create(**kwargs)
        return LLMResponse(
            blocks=[_to_dict(b) for b in resp.content],
            # The content is passed back unchanged so that thinking blocks stay intact.
            raw_content=resp.content,
            stop_reason=resp.stop_reason or "",
            input_tokens=getattr(resp.usage, "input_tokens", 0) or 0,
            output_tokens=getattr(resp.usage, "output_tokens", 0) or 0,
        )


@dataclass
class ScriptedLLM:
    """Replays a fixed list of responses (each a list of content-block dicts). Tests only."""
    script: list[list[dict]]
    model: str = "scripted-test-double"
    calls: list[dict] = field(default_factory=list)

    def chat(self, system: str, messages: list[dict], tools: list[dict]) -> LLMResponse:
        self.calls.append({"system": system, "messages": list(messages), "tools": tools})
        if not self.script:
            blocks = [{"type": "text", "text": "(script exhausted)"}]
        else:
            blocks = self.script.pop(0)
        stop = "tool_use" if any(b.get("type") == "tool_use" for b in blocks) else "end_turn"
        return LLMResponse(blocks=blocks, raw_content=blocks, stop_reason=stop,
                           input_tokens=100, output_tokens=20)
