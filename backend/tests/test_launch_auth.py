"""Launch blockers: Supabase JWT verification, fail-closed RLS, WhatsApp token."""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from fastapi.testclient import TestClient
from jwt.algorithms import ECAlgorithm, RSAAlgorithm

from app.auth import _decode, reset_jwks_clients
from app.config import get_settings
from app.db import apply_rls


def _clear_settings():
    get_settings.cache_clear()
    reset_jwks_clients()


@pytest.fixture(autouse=True)
def _restore_settings():
    yield
    _clear_settings()


def _hs256_token(secret: str, **claims) -> str:
    payload = {
        "sub": "11111111-1111-1111-1111-111111111111",
        "email": "member@example.com",
        "aud": "authenticated",
        "role": "authenticated",
        "exp": int(time.time()) + 3600,
        **claims,
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def test_supabase_hs256_legacy_jwt(monkeypatch):
    secret = "legacy-supabase-jwt-secret"
    monkeypatch.setenv("AUTH_MODE", "supabase")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", secret)
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    _clear_settings()
    token = _hs256_token(secret)
    claims = _decode(token)
    assert claims["email"] == "member@example.com"
    assert claims["aud"] == "authenticated"


def test_supabase_hs256_rejects_wrong_audience(monkeypatch):
    secret = "legacy-supabase-jwt-secret"
    monkeypatch.setenv("AUTH_MODE", "supabase")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", secret)
    _clear_settings()
    token = _hs256_token(secret, aud="anon")
    with pytest.raises(jwt.PyJWTError):
        _decode(token)


def test_supabase_hs256_requires_secret(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "supabase")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "")
    _clear_settings()
    token = _hs256_token("unused-secret")
    with pytest.raises(jwt.PyJWTError):
        _decode(token)


class _JwksHandler(BaseHTTPRequestHandler):
    jwks_body = b"{}"

    def do_GET(self):  # noqa: N802
        if self.path.endswith("/auth/v1/.well-known/jwks.json"):
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(self.jwks_body)
            return
        self.send_response(404)
        self.end_headers()

    def log_message(self, format, *args):  # noqa: A003
        return


def _serve_jwks(jwks: dict):
    _JwksHandler.jwks_body = json.dumps(jwks).encode("utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), _JwksHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, f"http://{host}:{port}"


def test_supabase_rs256_jwks(monkeypatch):
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_jwk = json.loads(RSAAlgorithm.to_jwk(private_key.public_key()))
    public_jwk["kid"] = "rsa-launch"
    public_jwk["use"] = "sig"
    public_jwk["alg"] = "RS256"
    server, base = _serve_jwks({"keys": [public_jwk]})
    try:
        monkeypatch.setenv("AUTH_MODE", "supabase")
        monkeypatch.setenv("SUPABASE_URL", base)
        monkeypatch.setenv("SUPABASE_JWT_SECRET", "")
        _clear_settings()
        token = jwt.encode(
            {
                "sub": "22222222-2222-2222-2222-222222222222",
                "email": "rsa@example.com",
                "aud": "authenticated",
                "exp": int(time.time()) + 3600,
            },
            private_key,
            algorithm="RS256",
            headers={"kid": "rsa-launch"},
        )
        claims = _decode(token)
        assert claims["email"] == "rsa@example.com"
    finally:
        server.shutdown()
        server.server_close()


def test_supabase_es256_jwks(monkeypatch):
    private_key = ec.generate_private_key(ec.SECP256R1())
    public_jwk = json.loads(ECAlgorithm.to_jwk(private_key.public_key()))
    public_jwk["kid"] = "ec-launch"
    public_jwk["use"] = "sig"
    public_jwk["alg"] = "ES256"
    server, base = _serve_jwks({"keys": [public_jwk]})
    try:
        monkeypatch.setenv("AUTH_MODE", "supabase")
        monkeypatch.setenv("SUPABASE_URL", base)
        monkeypatch.setenv("SUPABASE_JWT_SECRET", "")
        _clear_settings()
        token = jwt.encode(
            {
                "sub": "33333333-3333-3333-3333-333333333333",
                "email": "ec@example.com",
                "aud": "authenticated",
                "exp": int(time.time()) + 3600,
            },
            private_key,
            algorithm="ES256",
            headers={"kid": "ec-launch"},
        )
        claims = _decode(token)
        assert claims["email"] == "ec@example.com"
    finally:
        server.shutdown()
        server.server_close()


def test_dev_mode_login_still_uses_app_secret(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "dev")
    monkeypatch.setenv("APP_SECRET", "dev-app-secret")
    _clear_settings()
    token = jwt.encode(
        {"sub": "abc", "email": "dev@example.com", "exp": int(time.time()) + 3600},
        "dev-app-secret",
        algorithm="HS256",
    )
    claims = _decode(token)
    assert claims["email"] == "dev@example.com"


class _FailingConn:
    def execute(self, sql, params=None):
        raise RuntimeError("role dealflow_app is not available")


def test_apply_rls_fails_closed_in_production(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    _clear_settings()
    with pytest.raises(RuntimeError, match="dealflow_app"):
        apply_rls(_FailingConn())


def test_apply_rls_falls_back_outside_production(monkeypatch):
    monkeypatch.setenv("APP_ENV", "development")
    _clear_settings()
    apply_rls(_FailingConn())


@pytest.fixture(scope="module")
def client():
    psycopg = pytest.importorskip("psycopg")
    db_url = os.environ.get("DATABASE_URL", "postgresql://dealflow:dealflow@localhost:5432/dealflow")
    try:
        psycopg.connect(db_url).close()
    except Exception:
        pytest.skip("database not reachable")
    from app.main import app
    return TestClient(app)


def test_whatsapp_verify_rejects_when_token_unset(client, monkeypatch):
    monkeypatch.delenv("META_WHATSAPP_VERIFY_TOKEN", raising=False)
    monkeypatch.setenv("APP_SECRET", "should-never-be-used-as-verify-token")
    _clear_settings()
    res = client.get(
        "/api/webhooks/meta/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "should-never-be-used-as-verify-token",
            "hub.challenge": "challenge-token",
        },
    )
    assert res.status_code == 503
    assert "META_WHATSAPP_VERIFY_TOKEN" in res.text


def test_whatsapp_verify_accepts_dedicated_token(client, monkeypatch):
    monkeypatch.setenv("META_WHATSAPP_VERIFY_TOKEN", "meta-verify-secret")
    monkeypatch.setenv("APP_SECRET", "app-secret-must-not-match")
    _clear_settings()
    res = client.get(
        "/api/webhooks/meta/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "meta-verify-secret",
            "hub.challenge": "challenge-token",
        },
    )
    assert res.status_code == 200
    assert res.text == "challenge-token"


def test_whatsapp_verify_rejects_app_secret(client, monkeypatch):
    monkeypatch.setenv("META_WHATSAPP_VERIFY_TOKEN", "meta-verify-secret")
    monkeypatch.setenv("APP_SECRET", "app-secret-must-not-match")
    _clear_settings()
    res = client.get(
        "/api/webhooks/meta/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "app-secret-must-not-match",
            "hub.challenge": "challenge-token",
        },
    )
    assert res.status_code == 403


def test_dev_auth_endpoints_still_work_in_dev_mode(client, monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "dev")
    _clear_settings()
    email = f"launch-{int(time.time() * 1000)}@example.com"
    signup = client.post(
        "/api/auth/signup",
        json={"email": email, "password": "password-12", "full_name": "Launch Owner", "org_name": "Launch Org"},
    )
    assert signup.status_code == 200, signup.text
    login = client.post("/api/auth/login", json={"email": email, "password": "password-12"})
    assert login.status_code == 200, login.text
    assert login.json()["token"]
