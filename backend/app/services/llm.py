"""Multi-provider LLM access. Falls back to the grounded engine when no key is set."""
from __future__ import annotations

import os
from typing import Any

import httpx

from .anthropic_client import ai_available, complete as anthropic_complete


def provider_status() -> dict:
    anthropic = bool(os.environ.get("ANTHROPIC_API_KEY"))
    openai = bool(os.environ.get("OPENAI_API_KEY"))
    xai = bool(os.environ.get("XAI_API_KEY"))
    active = "grounded"
    if anthropic:
        active = "anthropic"
    elif openai:
        active = "openai"
    elif xai:
        active = "xai"
    return {
        "active": active,
        "anthropic": anthropic,
        "openai": openai,
        "xai": xai,
        "label": {
            "anthropic": "Anthropic",
            "openai": "OpenAI",
            "xai": "xAI",
            "grounded": "Grounded workspace data",
        }[active],
    }


def complete_chat(org_id: str, user_id: str, system: str, messages: list[dict], tools: list[dict] | None = None) -> dict[str, Any]:
    status = provider_status()
    if status["active"] == "anthropic" and ai_available():
        result = anthropic_complete(org_id, user_id, system=system, messages=messages, tier="reasoning", max_tokens=1500, tools=tools)
        result["provider"] = "anthropic"
        return result
    if status["active"] == "openai":
        return _openai_compat(
            "https://api.openai.com/v1/chat/completions",
            os.environ["OPENAI_API_KEY"],
            os.environ.get("OPENAI_MODEL", "gpt-4.1"),
            system, messages, "openai",
        )
    if status["active"] == "xai":
        return _openai_compat(
            "https://api.x.ai/v1/chat/completions",
            os.environ["XAI_API_KEY"],
            os.environ.get("XAI_MODEL", "grok-4"),
            system, messages, "xai",
        )
    return {"text": "", "tool_calls": [], "provider": "grounded", "mock": True}


def _openai_compat(url: str, api_key: str, model: str, system: str, messages: list[dict], provider: str) -> dict:
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": system}, *messages],
        "max_tokens": 1500,
    }
    try:
        with httpx.Client(timeout=30.0) as client:
            res = client.post(url, headers={"Authorization": f"Bearer {api_key}"}, json=payload)
        if res.status_code >= 400:
            return {"text": "", "tool_calls": [], "provider": provider, "mock": True}
        body = res.json()
        text = (((body.get("choices") or [{}])[0].get("message") or {}).get("content")) or ""
        return {"text": text, "tool_calls": [], "provider": provider, "mock": False}
    except Exception:
        return {"text": "", "tool_calls": [], "provider": provider, "mock": True}
