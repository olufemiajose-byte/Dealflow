"""SSRF-safe public website and funnel analyzer."""
from __future__ import annotations

import ipaddress
import re
import socket
import time
from urllib.parse import urlparse

import httpx

from .security import assert_public_http_url
from .untrusted import is_public_http_url, sanitize_untrusted

MAX_BYTES = 400_000
TIMEOUT = 8.0


def _resolved_public(host: str) -> bool:
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_reserved or ip.is_link_local or ip.is_multicast:
            return False
    return True


def analyze_url(url: str) -> dict:
    raw = (url or "").strip()
    if not raw:
        return {"ok": False, "error": "A website URL is required."}
    if not raw.startswith("http"):
        raw = "https://" + raw
    try:
        raw = assert_public_http_url(raw)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    host = urlparse(raw).hostname or ""
    if not _resolved_public(host):
        return {"ok": False, "error": "The host resolves to a private or blocked address."}
    started = time.perf_counter()
    try:
        with httpx.Client(follow_redirects=True, timeout=TIMEOUT, headers={"User-Agent": "DealFlowAnalyzer/1.0"}) as client:
            res = client.get(raw)
            final_host = urlparse(str(res.url)).hostname or ""
            if not is_public_http_url(str(res.url)) or not _resolved_public(final_host):
                return {"ok": False, "error": "Redirect target is not a public host."}
            content = res.content[:MAX_BYTES]
    except Exception as exc:
        return {"ok": False, "error": f"Public fetch failed: {exc.__class__.__name__}"}
    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    text = sanitize_untrusted(content.decode("utf-8", errors="replace"), limit=MAX_BYTES)
    title = _first(r"<title[^>]*>(.*?)</title>", text)
    h1 = _strip(_first(r"<h1[^>]*>(.*?)</h1>", text))
    headings = [_strip(h) for h in re.findall(r"<h[1-3][^>]*>(.*?)</h[1-3]>", text, re.I | re.S)[:12]]
    ctas = [_strip(c) for c in re.findall(r"<(?:a|button)[^>]*>(.*?)</(?:a|button)>", text, re.I | re.S)]
    ctas = [c for c in ctas if c and len(c) < 80][:12]
    fields = re.findall(r"<(?:input|select|textarea)[^>]*(?:name|placeholder)=[\"']([^\"']+)", text, re.I)[:20]
    viewport = bool(re.search(r'<meta[^>]+name=["\']viewport["\']', text, re.I))
    gaps = []
    if not h1:
        gaps.append("No H1 was present in the fetched HTML.")
    if not viewport:
        gaps.append("No mobile viewport tag was present.")
    if not fields:
        gaps.append("No named form fields were visible in the HTML.")
    if not any(re.search(r"apply|book|contact|get started|schedule|buy|quote", c, re.I) for c in ctas):
        gaps.append("No obvious primary CTA label was found.")
    return {
        "ok": res.status_code < 400,
        "status_code": res.status_code,
        "final_url": str(res.url),
        "title": title,
        "h1": h1,
        "headings": headings,
        "ctas": ctas,
        "form_fields": fields,
        "viewport": viewport,
        "bytes": len(content),
        "elapsed_ms": elapsed_ms,
        "gaps": gaps,
        "kind": "verified_public",
    }


def _first(pattern: str, text: str) -> str:
    m = re.search(pattern, text, re.I | re.S)
    return re.sub(r"\s+", " ", m.group(1)).strip()[:200] if m else ""


def _strip(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub("<[^>]+>", "", value or "")).strip()
