#!/usr/bin/env python3
"""Repeatable staging and throwaway-Postgres smoke test for DealFlow.

Exercises the Render/Supabase single-service deployment shape (FastAPI serving
both /api/* and the built frontend SPA) against either:

  1. A locally spawned uvicorn process (--spawn, optionally running migrations
     first with --migrate) backed by DATABASE_URL in dev-auth + mock-provider
     mode, OR
  2. An already-running local or staging deployment (--base-url https://...).

Usage:
    # Self-contained against a throwaway Postgres (migrates, boots uvicorn,
    # runs all API + SPA + cross-tenant checks, tears down uvicorn):
    DATABASE_URL=postgresql://dealflow:dealflow@localhost:5432/dealflow_smoke \\
        python scripts/smoke.py --spawn --migrate

    # Against a running dev-auth staging server:
    python scripts/smoke.py --base-url https://dealflow-staging.onrender.com

    # Against a Supabase-auth staging server (pass a test user's JWT):
    python scripts/smoke.py --base-url https://dealflow-staging.onrender.com --token "$JWT"
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from scripts_env import load_env  # noqa: E402


SENSITIVE_CONFIG_KEYS = {
    "database_url",
    "app_secret",
    "cron_secret",
    "anthropic_api_key",
    "supabase_service_role_key",
    "supabase_jwt_secret",
    "twilio_auth_token",
    "stripe_secret_key",
    "stripe_webhook_secret",
    "datatree_api_key",
}


class SmokeError(RuntimeError):
    pass


def _pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _request(
    base_url: str,
    method: str,
    path: str,
    *,
    token: str | None = None,
    body: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 20.0,
) -> tuple[int, dict[str, str], bytes]:
    url = base_url.rstrip("/") + path
    req_headers: dict[str, str] = {"Accept": "application/json"}
    if token:
        req_headers["Authorization"] = f"Bearer {token}"
    if headers:
        req_headers.update(headers)
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        req_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, dict(resp.headers.items()), resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers.items()), exc.read()


def _json(raw: bytes) -> Any:
    try:
        return json.loads(raw.decode("utf-8"))
    except Exception as exc:
        raise SmokeError(f"Expected JSON response, got: {raw[:200]!r}") from exc


def _expect(
    step: str,
    status: int,
    expected: int | tuple[int, ...],
    raw: bytes,
) -> Any:
    allowed = (expected,) if isinstance(expected, int) else expected
    if status not in allowed:
        raise SmokeError(f"{step}: expected HTTP {allowed}, got {status}: {raw.decode('utf-8', 'replace')[:400]}")
    return _json(raw) if raw else None


def _wait_for_health(
    base_url: str,
    proc: subprocess.Popen[bytes],
    log_file: Any | None = None,
    timeout: float = 30.0,
) -> None:
    deadline = time.monotonic() + timeout
    last_err = ""
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            out = ""
            if log_file is not None:
                log_file.flush()
                log_file.seek(0)
                out = log_file.read().decode("utf-8", "replace")
            raise SmokeError(f"uvicorn exited early (code {proc.returncode}):\n{out[-1500:]}")
        try:
            status, _, raw = _request(base_url, "GET", "/api/health", timeout=2.0)
            if status == 200 and _json(raw).get("ok") is True:
                return
            last_err = f"HTTP {status}: {raw[:200]!r}"
        except Exception as exc:
            last_err = str(exc)
        time.sleep(0.25)
    raise SmokeError(f"Timed out waiting for {base_url}/api/health ({last_err})")


def run_smoke(
    base_url: str,
    *,
    token: str | None = None,
    cron_secret: str | None = None,
    skip_frontend: bool = False,
) -> list[str]:
    passed: list[str] = []

    def ok(name: str, detail: str = "") -> None:
        msg = f"PASS  {name}" + (f" ({detail})" if detail else "")
        print(msg, flush=True)
        passed.append(msg)

    # 1. Health & security headers
    status, headers, raw = _request(base_url, "GET", "/api/health")
    data = _expect("GET /api/health", status, 200, raw)
    if data.get("ok") is not True:
        raise SmokeError(f"GET /api/health returned {data}")
    lower_headers = {k.lower(): v for k, v in headers.items()}
    for required_hdr in ("x-content-type-options", "x-frame-options", "referrer-policy"):
        if required_hdr not in lower_headers:
            raise SmokeError(f"Missing security header {required_hdr} on /api/health")
    ok("health + security headers", "ok=true")

    # 2. Public config & secret non-leakage
    status, _, raw = _request(base_url, "GET", "/api/config")
    cfg = _expect("GET /api/config", status, 200, raw)
    leaked = SENSITIVE_CONFIG_KEYS.intersection(cfg.keys())
    if leaked:
        raise SmokeError(f"/api/config leaked sensitive keys: {sorted(leaked)}")
    auth_mode = cfg.get("auth_mode")
    ok("public config", f"auth_mode={auth_mode} datatree_mock={cfg.get('datatree_mock')} ai_mock={cfg.get('ai_mock')}")

    # 3. Built SPA serving (Render single-service shape)
    if not skip_frontend:
        status, hdrs, raw = _request(base_url, "GET", "/", headers={"Accept": "text/html"})
        if status != 200:
            raise SmokeError(f"GET / expected 200 (built frontend/dist), got {status}")
        html = raw.decode("utf-8", "replace")
        if '<div id="root"' not in html:
            raise SmokeError("GET / did not return the built SPA index.html")
        ok("frontend SPA served", f"{len(raw)} bytes, content-type={hdrs.get('content-type', hdrs.get('Content-Type', ''))}")

    # 4. Unauthenticated access rejected
    status, _, _ = _request(base_url, "GET", "/api/auth/me")
    if status != 401:
        raise SmokeError(f"Unauthenticated GET /api/auth/me expected 401, got {status}")
    ok("unauthenticated rejection", "401")

    # 5. Auth (dev-auth signup + login, or caller-supplied bearer token)
    run_id = secrets.token_hex(4)
    if token is None:
        if auth_mode != "dev":
            raise SmokeError(
                f"Target server has auth_mode={auth_mode!r}; pass --token <JWT> to smoke-test authenticated routes."
            )
        email = f"smoke-{run_id}@example.com"
        password = f"SmokePass-{run_id}-1!"
        status, _, raw = _request(
            base_url,
            "POST",
            "/api/auth/signup",
            body={
                "email": email,
                "password": password,
                "full_name": f"Smoke Operator {run_id}",
                "org_name": f"Smoke Land Co {run_id}",
            },
        )
        signup = _expect("POST /api/auth/signup", status, 200, raw)
        if not signup.get("token"):
            raise SmokeError("signup did not return a token")
        status, _, raw = _request(
            base_url,
            "POST",
            "/api/auth/login",
            body={"email": email, "password": password},
        )
        login = _expect("POST /api/auth/login", status, 200, raw)
        token = login["token"]
        ok("dev-auth signup + login", email)

    status, _, raw = _request(base_url, "GET", "/api/auth/me", token=token)
    me = _expect("GET /api/auth/me", status, 200, raw)
    if not me.get("org", {}).get("id"):
        raise SmokeError(f"/api/auth/me missing org: {me}")
    ok("auth/me", f"org={me['org']['name']}")

    # 6. Onboarding interview (deterministic fallback) + complete (if not onboarded) + reveal
    status, _, raw = _request(
        base_url,
        "POST",
        "/api/onboarding/interview",
        token=token,
        body={"messages": [{"role": "user", "content": "I buy vacant land in Buncombe County NC"}]},
    )
    interview = _expect("POST /api/onboarding/interview", status, 200, raw)
    if not interview.get("message"):
        raise SmokeError(f"interview returned empty message: {interview}")

    if not me.get("onboarded"):
        status, _, raw = _request(
            base_url,
            "POST",
            "/api/onboarding/complete",
            token=token,
            body={
                "profile": {
                    "role_key": "land_investor",
                    "markets": ["Buncombe County NC"],
                    "goals": {"twelve_month": "Close 12 synthetic smoke deals"},
                    "experience_level": "seasoned",
                    "team_size": "solo",
                    "capital_range": "250k",
                    "bottleneck": "lead qualification",
                    "acquisition_strategy": "direct mail",
                    "exit_strategy": "retail flip",
                    "buy_box": {"counties": ["Buncombe"], "min_acreage": 2, "max_price": 75000},
                },
                "transcript": [
                    {"role": "user", "content": "I buy vacant land in Buncombe County NC"},
                    {"role": "assistant", "content": str(interview["message"])},
                ],
            },
        )
        complete = _expect("POST /api/onboarding/complete", status, 200, raw)
        if not complete.get("ok"):
            raise SmokeError(f"onboarding/complete failed: {complete}")

    status, _, raw = _request(base_url, "GET", "/api/onboarding/reveal", token=token)
    reveal = _expect("GET /api/onboarding/reveal", status, 200, raw)
    if not reveal.get("role_label") or not reveal.get("pillar_order"):
        raise SmokeError(f"onboarding/reveal incomplete: {reveal}")
    step_label = "onboarding interview + reveal (preserved profile)" if me.get("onboarded") else "onboarding interview + complete + reveal"
    ok(step_label, f"role={reveal['role_label']}")

    # 7. Synthetic business records: contact, property, search, deal, move, task, defects
    status, _, raw = _request(
        base_url,
        "POST",
        "/api/contacts",
        token=token,
        body={
            "first_name": "Synthetic",
            "last_name": f"Seller-{run_id}",
            "phone": "555-010-1234",
            "email": f"seller-{run_id}@example.com",
            "contact_type": "seller",
        },
    )
    contact = _expect("POST /api/contacts", status, 201, raw)

    status, _, raw = _request(
        base_url,
        "POST",
        "/api/properties",
        token=token,
        body={
            "apn": f"SMOKE-{run_id}",
            "address": "100 Ridge Trail",
            "city": "Asheville",
            "state": "NC",
            "county": "Buncombe",
            "acreage": 5.5,
            "property_type": "vacant_land",
            "owner_name": f"Synthetic Seller-{run_id}",
        },
    )
    prop = _expect("POST /api/properties", status, 201, raw)

    status, _, raw = _request(
        base_url,
        "POST",
        "/api/property/search",
        token=token,
        body={"apn": f"9648-22-{run_id[:4]}", "county": "Buncombe", "state": "NC"},
    )
    _expect("POST /api/property/search", status, 200, raw)

    due = (datetime.date.today() + datetime.timedelta(days=3)).isoformat()
    status, _, raw = _request(
        base_url,
        "POST",
        "/api/deals",
        token=token,
        body={
            "title": f"Smoke 5.5ac Ridge Trail ({run_id})",
            "stage": "opportunity",
            "property_id": str(prop["id"]),
            "primary_contact_id": str(contact["id"]),
            "value": 48000,
            "score": 72,
            "probability": 0.6,
            "next_action": "Verify road access and send offer",
            "next_action_due": due,
            "source_channel": "direct_mail",
        },
    )
    deal = _expect("POST /api/deals", status, 201, raw)
    deal_id = str(deal["id"])

    status, _, raw = _request(
        base_url,
        "POST",
        f"/api/deals/{deal_id}/move",
        token=token,
        body={"stage": "offer"},
    )
    _expect("POST /api/deals/{id}/move", status, 200, raw)

    status, _, raw = _request(base_url, "GET", f"/api/deals/{deal_id}", token=token)
    detail = _expect("GET /api/deals/{id}", status, 200, raw)
    if detail.get("stage") != "offer":
        raise SmokeError(f"Expected moved deal stage='offer', got {detail.get('stage')!r}")
    if not any(a.get("type") == "stage_change" for a in detail.get("activities", [])):
        raise SmokeError("Expected stage_change activity after moving deal")

    status, _, raw = _request(
        base_url,
        "POST",
        "/api/tasks",
        token=token,
        body={"title": f"Order title check ({run_id})", "deal_id": deal_id, "due_date": due},
    )
    _expect("POST /api/tasks", status, 201, raw)

    status, _, raw = _request(base_url, "GET", "/api/deals/defects", token=token)
    _expect("GET /api/deals/defects", status, 200, raw)
    ok("synthetic CRM + property + pipeline heartbeat", f"deal={deal_id}")

    # 8. AI fallback chat, briefing, KPI dashboard, nightly job
    status, _, raw = _request(
        base_url,
        "POST",
        "/api/ai/chat",
        token=token,
        body={"messages": [{"role": "user", "content": "What should I focus on today?"}]},
    )
    chat = _expect("POST /api/ai/chat", status, 200, raw)
    if not chat.get("message"):
        raise SmokeError(f"/api/ai/chat returned empty message: {chat}")

    status, _, raw = _request(base_url, "POST", "/api/briefings/rebuild", token=token)
    _expect("POST /api/briefings/rebuild", status, 200, raw)

    status, _, raw = _request(base_url, "GET", "/api/briefings/today", token=token)
    _expect("GET /api/briefings/today", status, 200, raw)

    status, _, raw = _request(base_url, "GET", "/api/kpis/dashboard", token=token)
    dash = _expect("GET /api/kpis/dashboard", status, 200, raw)
    if "metrics" not in dash or "capital" not in dash:
        raise SmokeError(f"/api/kpis/dashboard missing keys: {dash.keys()}")

    status, _, raw = _request(base_url, "POST", "/api/admin/run-nightly/me", token=token)
    nightly_me = _expect("POST /api/admin/run-nightly/me", status, 200, raw)
    if nightly_me.get("briefings", 0) < 1:
        raise SmokeError(f"Expected >=1 briefing from run-nightly/me, got {nightly_me}")
    ok("AI fallback + briefing + KPI dashboard + nightly/me", f"briefings={nightly_me['briefings']}")

    if cron_secret:
        status, _, _ = _request(base_url, "POST", "/api/admin/run-nightly")
        if status != 403:
            raise SmokeError(f"POST /api/admin/run-nightly without secret expected 403, got {status}")
        status, _, raw = _request(
            base_url,
            "POST",
            "/api/admin/run-nightly",
            headers={"X-Cron-Secret": cron_secret},
        )
        nightly_all = _expect("POST /api/admin/run-nightly", status, 200, raw)
        if not nightly_all.get("results"):
            raise SmokeError(f"Expected non-empty results from run-nightly, got {nightly_all}")
        ok("cron-protected run-nightly", f"orgs={len(nightly_all['results'])}")

    # 9. Cross-tenant API isolation (in dev-auth mode)
    if auth_mode == "dev":
        status, _, raw = _request(
            base_url,
            "POST",
            "/api/auth/signup",
            body={
                "email": f"smoke-b-{run_id}@example.com",
                "password": f"SmokePassB-{run_id}-1!",
                "full_name": f"Other Operator {run_id}",
                "org_name": f"Other Org {run_id}",
            },
        )
        token_b = _expect("POST /api/auth/signup (tenant B)", status, 200, raw)["token"]
        status, _, _ = _request(base_url, "GET", f"/api/deals/{deal_id}", token=token_b)
        if status != 404:
            raise SmokeError(f"Cross-tenant GET /api/deals/{deal_id} expected 404, got {status}")
        status, _, raw = _request(base_url, "GET", "/api/deals", token=token_b)
        b_deals = _expect("GET /api/deals (tenant B)", status, 200, raw)
        if any(str(d.get("id")) == deal_id for d in b_deals):
            raise SmokeError("Cross-tenant leak: tenant B listed tenant A's deal")
        ok("cross-tenant API isolation", "tenant B -> 404 + 0 leaked deals")

    return passed


def main() -> int:
    load_env()
    parser = argparse.ArgumentParser(description="DealFlow repeatable staging/local smoke check.")
    parser.add_argument("--base-url", help="Target base URL (e.g. http://127.0.0.1:8000 or staging URL)")
    parser.add_argument("--spawn", action="store_true", help="Spawn a local uvicorn server (Render startCommand shape)")
    parser.add_argument("--migrate", action="store_true", help="Run scripts/migrate.py before spawning")
    parser.add_argument("--token", default=None, help="Bearer JWT (required when targeting AUTH_MODE=supabase)")
    parser.add_argument("--cron-secret", default=os.environ.get("CRON_SECRET") or None, help="CRON_SECRET for /api/admin/run-nightly")
    parser.add_argument("--skip-frontend", action="store_true", help="Skip checking GET / for built frontend/dist")
    args = parser.parse_args()

    if not args.base_url and not args.spawn:
        args.spawn = True

    if args.migrate:
        if not os.environ.get("DATABASE_URL"):
            print("DATABASE_URL must be set when using --migrate.", file=sys.stderr)
            return 2
        res = subprocess.run([sys.executable, str(ROOT / "scripts" / "migrate.py")], cwd=ROOT)
        if res.returncode != 0:
            return res.returncode

    proc: subprocess.Popen[bytes] | None = None
    log_file: Any | None = None
    try:
        if args.spawn:
            if not os.environ.get("DATABASE_URL"):
                print("DATABASE_URL must be set when using --spawn.", file=sys.stderr)
                return 2
            port = _pick_free_port()
            base_url = f"http://127.0.0.1:{port}"
            cron_secret = args.cron_secret or secrets.token_hex(16)
            env = os.environ.copy()
            env["APP_ENV"] = "staging"
            env["AUTH_MODE"] = "dev"
            env["APP_SECRET"] = secrets.token_hex(24)
            env["DATATREE_MOCK"] = "true"
            env["TELEPHONY_MOCK"] = "true"
            env["AI_MOCK"] = "true"
            env["CRON_SECRET"] = cron_secret
            log_file = tempfile.TemporaryFile()
            proc = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
                cwd=ROOT / "backend",
                env=env,
                stdout=log_file,
                stderr=subprocess.STDOUT,
            )
            _wait_for_health(base_url, proc, log_file=log_file)
        else:
            base_url = args.base_url
            cron_secret = args.cron_secret

        checks = run_smoke(
            base_url,
            token=args.token,
            cron_secret=cron_secret,
            skip_frontend=args.skip_frontend,
        )
        print(f"\nSmoke passed: {len(checks)} checks against {base_url}")
        return 0
    except SmokeError as exc:
        print(f"FAIL  {exc}", file=sys.stderr)
        return 1
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        if log_file is not None:
            log_file.close()


if __name__ == "__main__":
    sys.exit(main())
