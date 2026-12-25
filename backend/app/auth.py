"""Authentication.

Two modes, one dependency.

dev:      the backend issues and verifies its own HS256 JWTs, so the entire
          product runs with nothing but Postgres. Email/password endpoints
          live in routes/auth_routes.py.
supabase: Supabase Auth owns credentials (email/password and Google OAuth).
          The frontend sends the Supabase access token; we verify it with the
          project JWT secret and just-in-time provision the org and user row
          on first sight.
"""
import hashlib
import hmac
import os
import time
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, Request

from .config import get_settings
from .db import q1, execute, jsonb


@dataclass
class CurrentUser:
    id: str
    org_id: str
    email: str
    full_name: str
    role_key: str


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


def _decode(token: str) -> dict:
    s = get_settings()
    if s.auth_mode == "supabase":
        return jwt.decode(
            token,
            s.supabase_jwt_secret,
            algorithms=["HS256"],
            audience="authenticated",
        )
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
    except jwt.PyJWTError:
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
