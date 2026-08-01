"""Request validation. Every endpoint takes a validated model."""
from datetime import date
from typing import Any, Optional
from pydantic import BaseModel, EmailStr, Field

STAGES = [
    "opportunity", "qualification", "analysis", "offer", "negotiation",
    "contract", "due_diligence", "closing", "disposition",
    "closed_won", "closed_lost", "filtered_out",
]
CONTACT_TYPES = ["seller", "buyer", "owner", "tenant", "client", "broker", "lender", "vendor"]


class SignupIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=120)
    org_name: Optional[str] = Field(default=None, max_length=120)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class DealIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    role_context: Optional[str] = None
    pillar: str = "acquire"
    stage: str = "opportunity"
    property_id: Optional[str] = None
    primary_contact_id: Optional[str] = None
    value: Optional[float] = None
    score: int = Field(default=50, ge=0, le=100)
    probability: float = Field(default=0.5, ge=0, le=1)
    next_action: Optional[str] = Field(default=None, max_length=500)
    next_action_due: Optional[date] = None
    owner_user_id: Optional[str] = None
    source_channel: Optional[str] = Field(default=None, max_length=100)


class DealUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=300)
    pillar: Optional[str] = None
    stage: Optional[str] = None
    property_id: Optional[str] = None
    primary_contact_id: Optional[str] = None
    value: Optional[float] = None
    score: Optional[int] = Field(default=None, ge=0, le=100)
    probability: Optional[float] = Field(default=None, ge=0, le=1)
    next_action: Optional[str] = Field(default=None, max_length=500)
    next_action_due: Optional[date] = None
    owner_user_id: Optional[str] = None
    status: Optional[str] = None
    source_channel: Optional[str] = Field(default=None, max_length=100)


class StageMoveIn(BaseModel):
    stage: str


class ContactIn(BaseModel):
    first_name: str = Field(default="", max_length=100)
    last_name: str = Field(default="", max_length=100)
    phone: Optional[str] = Field(default=None, max_length=40)
    email: Optional[str] = Field(default=None, max_length=200)
    mailing_address: Optional[str] = Field(default=None, max_length=400)
    contact_type: str = "seller"
    buy_criteria: dict[str, Any] = Field(default_factory=dict)


class ContactUpdate(ContactIn):
    first_name: Optional[str] = Field(default=None, max_length=100)
    contact_type: Optional[str] = None
    last_contacted_at: Optional[str] = None


class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    deal_id: Optional[str] = None
    due_date: Optional[date] = None
    assigned_user_id: Optional[str] = None


class TaskUpdateIn(BaseModel):
    title: Optional[str] = Field(default=None, max_length=300)
    done: Optional[bool] = None
    due_date: Optional[date] = None
    assigned_user_id: Optional[str] = None


class NoteIn(BaseModel):
    body: str = Field(min_length=1, max_length=20000)
    deal_id: Optional[str] = None
    contact_id: Optional[str] = None


class ActivityIn(BaseModel):
    type: str
    summary: str = Field(min_length=1, max_length=2000)
    deal_id: Optional[str] = None
    contact_id: Optional[str] = None


class PropertyIn(BaseModel):
    apn: Optional[str] = Field(default=None, max_length=60)
    address: Optional[str] = Field(default=None, max_length=300)
    city: Optional[str] = Field(default=None, max_length=120)
    state: Optional[str] = Field(default=None, max_length=2)
    zip: Optional[str] = Field(default=None, max_length=12)
    county: Optional[str] = Field(default=None, max_length=120)
    lat: Optional[float] = None
    lng: Optional[float] = None
    acreage: Optional[float] = None
    property_type: Optional[str] = Field(default=None, max_length=60)
    owner_name: Optional[str] = Field(default=None, max_length=200)
    owner_mailing_address: Optional[str] = Field(default=None, max_length=400)


class PropertySearchIn(BaseModel):
    apn: Optional[str] = Field(default=None, max_length=60)
    address: Optional[str] = Field(default=None, max_length=300)
    owner: Optional[str] = Field(default=None, max_length=200)
    county: Optional[str] = Field(default=None, max_length=120)
    state: Optional[str] = Field(default=None, max_length=2)


class CampaignIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    channel: str = "mail"
    status: str = "draft"
    stats: dict[str, Any] = Field(default_factory=dict)


class CampaignPiecesIn(BaseModel):
    archetype: str = "general"
    county: str = Field(default="", max_length=120)
    state: str = Field(default="", max_length=2)
    piece_types: list[str] = Field(default_factory=lambda: ["offer_letter", "postcard"])


class GenerateDocIn(BaseModel):
    template_id: Optional[str] = None
    template_key: Optional[str] = None
    deal_id: str


class TemplateUploadIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    doc_type: str = Field(default="contract", max_length=60)
    role_key: str = Field(default="", max_length=60)
    body_template: str = Field(min_length=1, max_length=200000)


class InterviewTurnIn(BaseModel):
    messages: list[dict[str, str]] = Field(default_factory=list, max_length=200)


class ChatIn(BaseModel):
    messages: list[dict[str, Any]] = Field(default_factory=list, max_length=100)


class ExecuteActionIn(BaseModel):
    action: dict[str, Any]


class KnowledgeUploadIn(BaseModel):
    kind: str = "document"
    content: str = Field(min_length=1, max_length=500000)
    source_ref: Optional[str] = Field(default=None, max_length=300)


class AutomationToggleIn(BaseModel):
    automation_key: str = Field(max_length=60)
    enabled: bool


class ReconfigureIn(BaseModel):
    role_key: str
    secondary_roles: list[str] = Field(default_factory=list)


class UnderwriteIn(BaseModel):
    deal_id: str
    calculator: Optional[str] = None
    inputs: dict[str, Any] = Field(default_factory=dict)


class BriefingActionIn(BaseModel):
    item_id: str
    action: dict[str, Any] = Field(default_factory=dict)


class InviteIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=128)
