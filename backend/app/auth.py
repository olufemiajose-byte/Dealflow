"""Authentication.

Two modes, one dependency.

dev:      the backend issues and verifies its own HS256 JWTs, so the entire
          product runs with nothing but Postgres. Email/password endpoints
          live in routes/auth_routes.py.
supabase: Supabase Auth owns credentials (email/password and Google OAuth).
          The frontend sends the Supabase access token. We verify modern
          asymmetric JWTs (ES256/RS256) against the project JWKS and legacy
          HS256 JWTs with the project JWT secret, then just-in-time provision
          the org and user row on first sight.
"""
import hashlib
import hmac
import os
import time
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, Request
from jwt import PyJWKClient

from .config import get_settings
from .db import q1, execute


@dataclass
class CurrentUser:
    id: str
    org_id: str
    email: str
    full_name: str
    role_key: str


_jwks_clients: dict[str, PyJWKClient] = {}


# Password hashing for dev mode: PBKDF2, no extra dependencies.

def hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    return salt.hex() + "$" + dk.hex()


def verify_password(password: str, stored: str) -> bool:
    try:
        salt_hex, dk_hex = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_hex), 200_000)
        return hmac.compare_digest(dk.hex(), dk_hex)
    except Exception:
        return False


def issue_token(user_id: str, email: str) -> str:
    s = get_settings()
    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": int(time.time()),
        "exp": int(time.time()) + 60 * 60 * 24 * 14,
        "iss": "dealflow-dev",
    }
    return jwt.encode(payload, s.app_secret, algorithm="HS256")


def _jwks_url(supabase_url: str) -> str:
    return supabase_url.rstrip("/") + "/auth/v1/.well-known/jwks.json"


def _jwks_client(supabase_url: str) -> PyJWKClient:
    url = _jwks_url(supabase_url)
    client = _jwks_clients.get(url)
    if client is None:
        client = PyJWKClient(url, cache_keys=True, lifespan=3600)
        _jwks_clients[url] = client
    return client


def reset_jwks_clients() -> None:
    """Drop cached JWKS clients. Used by tests that point at a local JWKS."""
    _jwks_clients.clear()


def _decode_supabase(token: str) -> dict:
    s = get_settings()
    header = jwt.get_unverified_header(token)
    alg = str(header.get("alg") or "")
    if alg in {"ES256", "RS256"}:
        if not s.supabase_url:
            raise jwt.InvalidTokenError("Supabase URL is not configured")
        signing_key = _jwks_client(s.supabase_url).get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256", "RS256"],
            audience="authenticated",
        )
    if alg == "HS256":
        if not s.supabase_jwt_secret:
            raise jwt.InvalidTokenError("Supabase JWT secret is not configured")
        return jwt.decode(
            token,
            s.supabase_jwt_secret,
            algorithms=["HS256"],
            audience="authenticated",
        )
    raise jwt.InvalidTokenError("Unsupported token algorithm")


def _decode(token: str) -> dict:
    s = get_settings()
    if s.auth_mode == "supabase":
        return _decode_supabase(token)
    return jwt.decode(token, s.app_secret, algorithms=["HS256"])


def _provision_supabase_user(sub: str, email: str) -> dict:
    """First sight of a Supabase-authenticated user: give them an org of one.

    Solo operators are an org of one; teams share an org via invite.
    """
    org = q1("insert into organizations (name) values (%s) returning id", (email.split("@")[0],))
    user = q1(
        "insert into users (id, org_id, email, full_name) values (%s, %s, %s, %s) returning *",
        (sub, org["id"], email, email.split("@")[0]),
    )
    execute(
        "insert into profiles (org_id, user_id) values (%s, %s) on conflict do nothing",
        (org["id"], user["id"]),
    )
    return user


def get_current_user(request: Request) -> CurrentUser:
    authz = request.headers.get("authorization", "")
    if not authz.lower().startswith("bearer "):
        raise HTTPException(401, "Missing bearer token")
    token = authz.split(" ", 1)[1].strip()
    try:
        claims = _decode(token)
    except (jwt.PyJWTError, jwt.PyJWKClientError):
        raise HTTPException(401, "Invalid or expired token")
    sub = claims.get("sub")
    if not sub:
        raise HTTPException(401, "Token has no subject")
    user = q1("select * from users where id = %s", (sub,))
    if not user and get_settings().auth_mode == "supabase":
        user = _provision_supabase_user(sub, claims.get("email", f"{sub}@unknown.local"))
    if not user:
        raise HTTPException(401, "Unknown user")
    from .db import set_request_org
    set_request_org(str(user["org_id"]))
    return CurrentUser(
        id=str(user["id"]),
        org_id=str(user["org_id"]),
        email=user["email"],
        full_name=user["full_name"],
        role_key=user["role_key"],
    )


CurrentUserDep = Depends(get_current_user)
