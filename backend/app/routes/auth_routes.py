"""Dev-mode auth endpoints. In supabase mode the frontend talks to Supabase
Auth directly and these endpoints return 400 pointing there."""
from fastapi import APIRouter, HTTPException, Depends

from ..auth import (
    CurrentUser, get_current_user, hash_password, verify_password, issue_token,
)
from ..config import get_settings
from ..db import q1, execute
from ..schemas import SignupIn, LoginIn

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _dev_only():
    if get_settings().auth_mode != "dev":
        raise HTTPException(400, "This deployment uses Supabase Auth. Sign in through the app.")


@router.post("/signup")
def signup(body: SignupIn):
    _dev_only()
    if q1("select id from users where email = %s", (body.email,)):
        raise HTTPException(409, "An account with this email already exists.")
    org = q1(
        "insert into organizations (name) values (%s) returning id",
        (body.org_name or body.full_name,),
    )
    user = q1(
        "insert into users (org_id, email, full_name, password_hash) values (%s, %s, %s, %s) returning *",
        (org["id"], body.email, body.full_name, hash_password(body.password)),
    )
    execute(
        "insert into profiles (org_id, user_id) values (%s, %s)",
        (org["id"], user["id"]),
    )
    return {"token": issue_token(user["id"], user["email"]), "user_id": str(user["id"])}


@router.post("/login")
def login(body: LoginIn):
    _dev_only()
    user = q1("select * from users where email = %s", (body.email,))
    if not user or not user.get("password_hash") or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(401, "Invalid email or password.")
    return {"token": issue_token(user["id"], user["email"]), "user_id": str(user["id"])}


@router.get("/me")
def me(user: CurrentUser = Depends(get_current_user)):
    profile = q1(
        "select * from profiles where org_id = %s and user_id = %s",
        (user.org_id, user.id),
    )
    org = q1("select id, name, plan from organizations where id = %s", (user.org_id,))
    return {
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name, "role_key": user.role_key},
        "org": org,
        "profile": profile,
        "onboarded": bool(profile and profile.get("completed_at")),
    }
