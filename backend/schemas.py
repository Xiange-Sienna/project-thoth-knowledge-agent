"""Pydantic request/response models (snake_case only)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, EmailStr, Field


# --- Shared -----------------------------------------------------------------
class TokenUsage(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    model: str


class SourcesBundle(BaseModel):
    interviews: list[str] = Field(default_factory=list)
    materials: list[str] = Field(default_factory=list)


class QuerySourceRef(BaseModel):
    entry_id: str
    sme_name: str
    topic: str


# --- SME --------------------------------------------------------------------
class SMECreate(BaseModel):
    name: str
    specialization: str
    sub_areas: list[str]
    contact_email: EmailStr


class SMEResponse(BaseModel):
    sme_id: str
    name: str
    specialization: str
    sub_areas: list[str]
    contact_email: EmailStr
    created_at: str


class SMEListResponse(BaseModel):
    smes: list[SMEResponse]


# --- Interview --------------------------------------------------------------
class InterviewCreate(BaseModel):
    topic: str


class InterviewSummary(BaseModel):
    interview_id: str
    topic: str
    status: str
    created_at: str


class InterviewListResponse(BaseModel):
    interviews: list[InterviewSummary]


class InterviewCreateResponse(BaseModel):
    interview_id: str
    sme_id: str
    topic: str
    status: str
    created_at: str


class TurnCreate(BaseModel):
    sme_response: str


class TurnResponse(BaseModel):
    turn_number: int
    sme_response: str
    agent_follow_up: str | None
    timestamp: str
    usage: TokenUsage | None = None


class InterviewTurnItem(BaseModel):
    turn_number: int
    sme_response: str
    agent_follow_up: str | None
    timestamp: str


class InterviewDetailResponse(BaseModel):
    interview_id: str
    sme_id: str
    topic: str
    status: str
    turns: list[InterviewTurnItem]


# --- Knowledge --------------------------------------------------------------
class SynthesizeRequest(BaseModel):
    interview_ids: list[str]
    material_ids: list[str] = Field(default_factory=list)
    topic: str


class KnowledgeEntryResponse(BaseModel):
    entry_id: str
    sme_id: str | None = None
    topic: str
    status: str
    content: str
    sources: SourcesBundle
    created_at: str
    updated_at: str | None = None
    usage: TokenUsage | None = None


class KnowledgeEntryPublic(BaseModel):
    """Knowledge entry without usage (GET/LIST/PUT)."""

    entry_id: str
    sme_id: str | None = None
    topic: str
    status: str
    content: str
    sources: SourcesBundle
    created_at: str
    updated_at: str | None = None


class KnowledgeListResponse(BaseModel):
    entries: list[KnowledgeEntryPublic]


class KnowledgeUpdateRequest(BaseModel):
    content: str


class KnowledgeApproveResponse(BaseModel):
    entry_id: str
    status: str
    approved_at: str


class KnowledgeAdminApproveResponse(BaseModel):
    entry_id: str
    status: str
    admin_approved_at: str


class KnowledgeRejectRequest(BaseModel):
    reason: str | None = None


class KnowledgeRejectResponse(BaseModel):
    entry_id: str
    status: str
    rejected_at: str


# --- Query ------------------------------------------------------------------
class QueryRequest(BaseModel):
    question: str
    session_id: str


class QueryResponse(BaseModel):
    answer: str
    grounded: bool
    sources: list[QuerySourceRef]
    disclaimer: str | None
    session_id: str
    response_type: str = "answer"
    routed_to: list[dict[str, Any]] | None = None
    timestamp: str
    usage: TokenUsage | None = None


# --- Materials --------------------------------------------------------------
class MaterialCreate(BaseModel):
    filename: str
    content: str


class MaterialResponse(BaseModel):
    material_id: str
    sme_id: str
    filename: str
    status: str
    created_at: str


class MaterialDetailResponse(BaseModel):
    material_id: str
    sme_id: str
    filename: str
    content: str
    status: str
    created_at: str


class MaterialListResponse(BaseModel):
    materials: list[MaterialResponse]


# --- Auth -------------------------------------------------------------------
class LoginRequest(BaseModel):
    email: str
    password: str


class LoginResponse(BaseModel):
    role: str
    email: str
    token: str


# --- System -----------------------------------------------------------------
class HealthResponse(BaseModel):
    status: str
    timestamp: str


class PurgeResponse(BaseModel):
    status: str
    message: str


class ResetResponse(BaseModel):
    status: str
    message: str


def error_detail(message: str, code: str) -> dict[str, str]:
    return {"error": message, "code": code}
