"""SSRF-safe Playwright funnel audit with HTTP fallback when Playwright is absent."""
from __future__ import annotations

import time
from typing import Any
from urllib.parse import urlparse

from .security import assert_public_http_url
from .untrusted import sanitize_untrusted
from .website import analyze_url

DESKTOP = {"width": 1440, "height": 900}
MOBILE = {"width": 390, "height": 844}


def audit_funnel(url: str) -> dict[str, Any]:
    try:
        target = assert_public_http_url(url)
    except ValueError as exc:
        return {"ok": False, "error": str(exc), "blocked": True}
    desktop = _audit_viewport(target, DESKTOP, "desktop")
    mobile = _audit_viewport(target, MOBILE, "mobile")
    html = analyze_url(target)
    broken = []
    for shot in (desktop, mobile):
        if shot.get("http_status") and int(shot["http_status"]) >= 400:
            broken.append(f"{shot['viewport']} returned HTTP {shot['http_status']}")
        if shot.get("console_errors"):
            broken.append(f"{shot['viewport']} console errors: {len(shot['console_errors'])}")
        if shot.get("form_errors"):
            broken.extend(shot["form_errors"])
    return {
        "ok": bool(desktop.get("ok") or mobile.get("ok") or html.get("ok")),
        "url": target,
        "host": urlparse(target).hostname,
        "desktop": desktop,
        "mobile": mobile,
        "html": html,
        "broken": broken,
        "mobile_form_errors": bool(mobile.get("form_errors") or (html.get("gaps") and not html.get("viewport"))),
        "load_ms": {
            "desktop": desktop.get("elapsed_ms"),
            "mobile": mobile.get("elapsed_ms"),
        },
    }


def _audit_viewport(url: str, viewport: dict, label: str) -> dict:
    started = time.perf_counter()
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        fallback = analyze_url(url)
        return {
            "ok": bool(fallback.get("ok")),
            "viewport": label,
            "engine": "http_fallback",
            "http_status": fallback.get("status_code"),
            "elapsed_ms": fallback.get("elapsed_ms"),
            "console_errors": [],
            "form_errors": fallback.get("gaps") or [],
            "screenshot": None,
            "note": "Playwright is not installed. HTML inspection ran instead of a browser audit.",
        }
    console_errors: list[str] = []
    page_errors: list[str] = []
    status = None
    screenshot_b64 = None
    forms = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport=viewport, java_script_enabled=True)
            page = context.new_page()
            page.on("console", lambda msg: console_errors.append(sanitize_untrusted(msg.text, 300)) if msg.type == "error" else None)
            page.on("pageerror", lambda exc: page_errors.append(sanitize_untrusted(str(exc), 300)))
            response = page.goto(url, wait_until="domcontentloaded", timeout=15000)
            status = response.status if response else None
            forms = page.eval_on_selector_all(
                "form",
                "els => els.map(f => ({action: f.getAttribute('action'), inputs: f.querySelectorAll('input,select,textarea').length}))",
            )
            png = page.screenshot(full_page=False)
            import base64
            screenshot_b64 = base64.b64encode(png).decode("ascii")
            browser.close()
    except Exception as exc:
        return {
            "ok": False,
            "viewport": label,
            "engine": "playwright",
            "error": exc.__class__.__name__,
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
            "console_errors": console_errors + page_errors,
            "form_errors": [],
            "screenshot": None,
        }
    form_errors = []
    if not forms:
        form_errors.append("No form was present on the audited page.")
    elif any(int(f.get("inputs") or 0) == 0 for f in forms):
        form_errors.append("A form rendered with no inputs.")
    return {
        "ok": bool(status and status < 400),
        "viewport": label,
        "engine": "playwright",
        "http_status": status,
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 1),
        "console_errors": (console_errors + page_errors)[:20],
        "form_errors": form_errors,
        "forms": forms,
        "screenshot": screenshot_b64[:200] + "..." if screenshot_b64 else None,
        "screenshot_bytes": len(screenshot_b64 or ""),
    }
