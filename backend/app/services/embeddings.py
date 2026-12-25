"""Embedding writer with provider endpoints and a deterministic local fallback."""
from __future__ import annotations

import hashlib
import math
import os
from typing import Iterable

import httpx

DIM = 1024


def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def local_embed(text: str, dim: int = DIM) -> list[float]:
    vec = [0.0] * dim
    tokens = [t for t in (text or "").lower().split() if t]
    if not tokens:
        tokens = ["empty"]
    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        for i in range(0, min(len(digest), 32), 2):
            idx = int.from_bytes(digest[i:i + 2], "big") % dim
            sign = 1.0 if digest[i] % 2 == 0 else -1.0
            vec[idx] += sign
    return _normalize(vec)


def embed_text(text: str) -> tuple[list[float], str]:
    text = text or ""
    openai = os.environ.get("OPENAI_API_KEY")
    xai = os.environ.get("XAI_API_KEY")
    endpoint = os.environ.get("EMBEDDING_API_URL")
    model = os.environ.get("EMBEDDING_MODEL") or "text-embedding-3-small"
    try:
        if endpoint and (openai or xai or os.environ.get("EMBEDDING_API_KEY")):
            key = os.environ.get("EMBEDDING_API_KEY") or openai or xai
            return _remote(endpoint, key, model, text), "remote"
        if openai:
            return _remote("https://api.openai.com/v1/embeddings", openai, model, text), "openai"
        if xai:
            return _remote("https://api.x.ai/v1/embeddings", xai, os.environ.get("XAI_EMBEDDING_MODEL") or "v1", text), "xai"
    except Exception:
        pass
    return local_embed(text), "local"


def _remote(url: str, api_key: str, model: str, text: str) -> list[float]:
    with httpx.Client(timeout=20.0) as client:
        res = client.post(url, headers={"Authorization": f"Bearer {api_key}"}, json={"model": model, "input": text[:8000]})
    if res.status_code >= 400:
        raise RuntimeError(f"Embedding provider returned {res.status_code}")
    body = res.json()
    vec = ((body.get("data") or [{}])[0].get("embedding")) or body.get("embedding")
    if not vec:
        raise RuntimeError("Embedding provider returned no vector")
    values = [float(v) for v in vec]
    if len(values) < DIM:
        values = values + [0.0] * (DIM - len(values))
    return _normalize(values[:DIM])


def cosine(a: Iterable[float], b: Iterable[float]) -> float:
    left = list(a)
    right = list(b)
    n = min(len(left), len(right))
    if not n:
        return 0.0
    dot = sum(left[i] * right[i] for i in range(n))
    na = math.sqrt(sum(left[i] * left[i] for i in range(n))) or 1.0
    nb = math.sqrt(sum(right[i] * right[i] for i in range(n))) or 1.0
    return dot / (na * nb)
