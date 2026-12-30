"""Public funnel endpoints. Rate-limited by the global IP limiter."""
from fastapi import APIRouter
from pydantic import BaseModel, EmailStr, Field

from ..services.funnel import INDUSTRIES, register_webinar, run_diagnostic, submit_application, verticals

router = APIRouter(prefix="/api/funnel", tags=["funnel"])


class DiagnosticIn(BaseModel):
    website: str | None = Field(default=None, max_length=300)
    industry: str = Field(min_length=2, max_length=80)
    revenue_range: str | None = Field(default=None, max_length=40)
    employees: str | None = Field(default=None, max_length=40)
    objectives: str | None = Field(default=None, max_length=2000)
    challenges: str | None = Field(default=None, max_length=2000)


class ApplicationIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    company: str = Field(min_length=2, max_length=160)
    website: str | None = Field(default=None, max_length=300)
    industry: str = Field(min_length=2, max_length=80)
    ownership_role: str = Field(min_length=2, max_length=80)
    revenue_range: str = Field(min_length=2, max_length=40)
    employees: str = Field(min_length=1, max_length=40)
    objectives: str | None = Field(default=None, max_length=2000)
    constraints: str | None = Field(default=None, max_length=2000)
    systems: str | None = Field(default=None, max_length=500)
    attribution: str | None = Field(default=None, max_length=200)
    tier: str | None = Field(default="private", max_length=40)


class WebinarIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    industry: str | None = Field(default=None, max_length=80)
    revenue_range: str | None = Field(default=None, max_length=40)
    employees: str | None = Field(default=None, max_length=40)
    constraint_note: str | None = Field(default=None, max_length=500)
    software: str | None = Field(default=None, max_length=300)


@router.get("/verticals")
def get_verticals():
    return {"verticals": verticals(), "industries": INDUSTRIES}


@router.post("/diagnostic")
def diagnostic(body: DiagnosticIn):
    return run_diagnostic(body.model_dump())


@router.post("/apply")
def apply(body: ApplicationIn):
    return submit_application(body.model_dump())


@router.post("/webinar")
def webinar(body: WebinarIn):
    return register_webinar(body.model_dump())
