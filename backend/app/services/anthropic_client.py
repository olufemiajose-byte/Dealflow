"""Anthropic API access for the whole product, with metering and a mock mode.

Opus-class model for reasoning and briefings, Sonnet-class for drafting and
triage. Prompt caching on system context. Per-user token usage is metered and
stored daily. When no key is configured (or AI_MOCK=true) every caller gets a
deterministic fallback so the entire product runs before credentials load.
"""
import logging
from typing import Any

from ..config import get_settings
from ..db import execute

log = logging.getLogger("dealflow.ai")


def ai_available() -> bool:
    s = get_settings()
    return bool(s.anthropic_api_key) and not s.ai_mock


def _client():
    import anthropic
    return anthropic.Anthropic(api_key=get_settings().anthropic_api_key)


def meter(org_id: str, user_id: str, model: str, input_tokens: int, output_tokens: int) -> None:
    execute(
        """
        insert into ai_usage (org_id, user_id, usage_date, model, input_tokens, output_tokens, requests)
        values (%s, %s, current_date, %s, %s, %s, 1)
        on conflict (org_id, user_id, usage_date, model) do update set
          input_tokens = ai_usage.input_tokens + excluded.input_tokens,
          output_tokens = ai_usage.output_tokens + excluded.output_tokens,
          requests = ai_usage.requests + 1
        """,
        (org_id, user_id, model, input_tokens, output_tokens),
    )


def complete(
    org_id: str,
    user_id: str,
    system: str,
    messages: list[dict[str, Any]],
    tier: str = "drafting",
    max_tokens: int = 2000,
    tools: list[dict] | None = None,
) -> dict[str, Any]:
    """Run one completion. Returns {text, tool_calls, stop_reason}.

    The system prompt is sent with cache_control so repeated context (role
    config, profile, knowledge) is cached across turns.
    """
    s = get_settings()
    model = s.model_reasoning if tier == "reasoning" else s.model_drafting
    if not ai_available():
        return {"text": "", "tool_calls": [], "stop_reason": "mock", "mock": True}
    client = _client()
    kwargs: dict[str, Any] = {
        "model": model,
        "max_tokens": max_tokens,
        "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        "messages": messages,
    }
    if tools:
        kwargs["tools"] = tools
    try:
        resp = client.messages.create(**kwargs)
    except Exception:
        log.exception("anthropic call failed")
        return {"text": "", "tool_calls": [], "stop_reason": "error", "mock": True}
    meter(org_id, user_id, model, resp.usage.input_tokens, resp.usage.output_tokens)
    text_parts = [b.text for b in resp.content if b.type == "text"]
    tool_calls = [
        {"id": b.id, "name": b.name, "input": b.input}
        for b in resp.content if b.type == "tool_use"
    ]
    return {
        "text": "\n".join(text_parts).strip(),
        "tool_calls": tool_calls,
        "stop_reason": resp.stop_reason,
        "mock": False,
    }
