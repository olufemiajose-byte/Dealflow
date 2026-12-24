"""Multi-provider LLM access with structured tool calling for Anthropic, OpenAI, and xAI."""
from __future__ import annotations

import json
import os
from typing import Any, Callable

import httpx

from .anthropic_client import ai_available, complete as anthropic_complete

MAX_TOOL_ROUNDS = 6
DEFAULT_MAX_TOKENS = 4000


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


def _openai_tools(tools: list[dict] | None) -> list[dict]:
    out = []
    for tool in tools or []:
        out.append({
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool.get("description") or "",
                "parameters": tool.get("input_schema") or {"type": "object", "properties": {}},
            },
        })
    return out


def complete_chat(
    org_id: str,
    user_id: str,
    system: str,
    messages: list[dict],
    tools: list[dict] | None = None,
    max_tokens: int = DEFAULT_MAX_TOKENS,
) -> dict[str, Any]:
    status = provider_status()
    if status["active"] == "anthropic" and ai_available():
        result = anthropic_complete(
            org_id, user_id, system=system, messages=messages, tier="reasoning",
            max_tokens=max(max_tokens, DEFAULT_MAX_TOKENS), tools=tools,
        )
        result["provider"] = "anthropic"
        return result
    if status["active"] == "openai":
        return _openai_compat(
            "https://api.openai.com/v1/chat/completions",
            os.environ["OPENAI_API_KEY"],
            os.environ.get("OPENAI_MODEL", "gpt-4.1"),
            system, messages, "openai", tools, max_tokens,
        )
    if status["active"] == "xai":
        return _openai_compat(
            "https://api.x.ai/v1/chat/completions",
            os.environ["XAI_API_KEY"],
            os.environ.get("XAI_MODEL", "grok-4"),
            system, messages, "xai", tools, max_tokens,
        )
    return {"text": "", "tool_calls": [], "provider": "grounded", "mock": True}


def _openai_compat(
    url: str,
    api_key: str,
    model: str,
    system: str,
    messages: list[dict],
    provider: str,
    tools: list[dict] | None,
    max_tokens: int,
) -> dict:
    payload: dict[str, Any] = {
        "model": model,
        "messages": [{"role": "system", "content": system}, *messages],
        "max_tokens": max(max_tokens, DEFAULT_MAX_TOKENS),
    }
    converted = _openai_tools(tools)
    if converted:
        payload["tools"] = converted
        payload["tool_choice"] = "auto"
    try:
        with httpx.Client(timeout=45.0) as client:
            res = client.post(url, headers={"Authorization": f"Bearer {api_key}"}, json=payload)
        if res.status_code >= 400:
            return {"text": "", "tool_calls": [], "provider": provider, "mock": True}
        body = res.json()
        message = ((body.get("choices") or [{}])[0].get("message") or {})
        text = message.get("content") or ""
        tool_calls = []
        for call in message.get("tool_calls") or []:
            fn = call.get("function") or {}
            raw_args = fn.get("arguments") or "{}"
            try:
                parsed = json.loads(raw_args) if isinstance(raw_args, str) else (raw_args or {})
            except json.JSONDecodeError:
                parsed = {}
            tool_calls.append({
                "id": call.get("id") or fn.get("name"),
                "name": fn.get("name"),
                "input": parsed,
            })
        return {"text": text, "tool_calls": tool_calls, "provider": provider, "mock": False, "raw_message": message}
    except Exception:
        return {"text": "", "tool_calls": [], "provider": provider, "mock": True}


def run_tool_loop(
    org_id: str,
    user_id: str,
    system: str,
    messages: list[dict],
    tools: list[dict],
    execute_read: Callable[[str, dict], dict],
    read_tool_names: set[str],
    complete_fn: Callable[..., dict] | None = None,
    max_rounds: int = MAX_TOOL_ROUNDS,
) -> dict[str, Any]:
    """Run up to max_rounds of tool calling. Read tools execute immediately.

    Write tools are returned as proposals and never auto-committed.
    """
    complete_fn = complete_fn or complete_chat
    history = list(messages)
    write_calls: list[dict] = []
    last: dict[str, Any] = {"text": "", "tool_calls": [], "provider": provider_status()["active"]}
    for _ in range(max_rounds):
        last = complete_fn(org_id, user_id, system, history, tools=tools, max_tokens=DEFAULT_MAX_TOKENS)
        calls = last.get("tool_calls") or []
        reads = [c for c in calls if c.get("name") in read_tool_names]
        writes = [c for c in calls if c.get("name") not in read_tool_names]
        write_calls.extend(writes)
        if not reads:
            break
        provider = last.get("provider") or provider_status()["active"]
        if provider == "anthropic":
            assistant_content: list[dict] = []
            if last.get("text"):
                assistant_content.append({"type": "text", "text": last["text"]})
            for call in reads:
                assistant_content.append({
                    "type": "tool_use",
                    "id": call.get("id") or call["name"],
                    "name": call["name"],
                    "input": call.get("input") or {},
                })
            history.append({"role": "assistant", "content": assistant_content})
            tool_results = []
            for call in reads:
                result = execute_read(call["name"], call.get("input") or {})
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": call.get("id") or call["name"],
                    "content": json.dumps(result, default=str)[:12000],
                })
            history.append({"role": "user", "content": tool_results})
        else:
            history.append({
                "role": "assistant",
                "content": last.get("text") or "",
                "tool_calls": [
                    {
                        "id": call.get("id") or call["name"],
                        "type": "function",
                        "function": {"name": call["name"], "arguments": json.dumps(call.get("input") or {})},
                    }
                    for call in reads
                ],
            })
            for call in reads:
                result = execute_read(call["name"], call.get("input") or {})
                history.append({
                    "role": "tool",
                    "tool_call_id": call.get("id") or call["name"],
                    "content": json.dumps(result, default=str)[:12000],
                })
    last["tool_calls"] = write_calls
    last["read_rounds"] = True
    return last
