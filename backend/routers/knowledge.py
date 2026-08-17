"""Knowledge synthesis, listing, edits, approval workflow."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Body, HTTPException, Query, status

import ai
import db
from config import get_settings
from prompts import SYNTHESIS_SYSTEM_PROMPT
from schemas import (
    KnowledgeAdminApproveResponse,
    KnowledgeApproveResponse,
    KnowledgeEntryPublic,
    KnowledgeEntryResponse,
    KnowledgeListResponse,
    KnowledgeRejectRequest,
    KnowledgeRejectResponse,
    KnowledgeUpdateRequest,
    SourcesBundle,
    SynthesizeRequest,
    TokenUsage,
    error_detail,
)

router = APIRouter(tags=["knowledge"])


def _now_z() -> str:
    return datetime.now(tz=UTC).isoformat().replace("+00:00", "Z")


def _row_to_public(row: dict, *, material_ids: list[str] | None = None) -> KnowledgeEntryPublic:
    interviews = list(row.get("source_interviews") or [])
    materials = list(material_ids) if material_ids is not None else []
    return KnowledgeEntryPublic(
        entry_id=row["entry_id"],
        sme_id=row.get("sme_id"),
        topic=row["topic"],
        status=row["status"],
        content=row["content"],
        sources=SourcesBundle(interviews=interviews, materials=materials),
        created_at=row["created_at"],
        updated_at=row.get("updated_at"),
    )


def _ensure_same_sme_from_interviews(interview_ids: list[str]) -> str:
    if not interview_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_detail("interview_ids must not be empty", "VALIDATION_ERROR"),
        )
    sme_ids: set[str] = set()
    for iid in interview_ids:
        inv = db.get_interview(iid)
        if not inv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=error_detail(f"Interview not found: {iid}", "INTERVIEW_NOT_FOUND"),
            )
        sme_ids.add(inv["sme_id"])
    if len(sme_ids) != 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_detail(
                "All interview_ids must belong to the same SME",
                "INTERVIEW_SME_MISMATCH",
            ),
        )
    return next(iter(sme_ids))


@router.post("/smes/{sme_id}/knowledge/synthesize", response_model=KnowledgeEntryResponse, status_code=status.HTTP_201_CREATED)
def synthesize_knowledge(sme_id: str, body: SynthesizeRequest) -> KnowledgeEntryResponse:
    derived_sme = _ensure_same_sme_from_interviews(body.interview_ids)
    if derived_sme != sme_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error_detail("sme_id does not match interviews", "SME_MISMATCH"),
        )
    if not db.get_sme(sme_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_detail("SME not found", "SME_NOT_FOUND"),
        )

    transcript = db.fetch_turns_text_for_interviews(body.interview_ids)
    settings = get_settings()
    sme_row = db.get_sme(sme_id)
    sme_name = sme_row["name"] if sme_row else "Unknown"
    messages = [
        {
            "role": "system",
            "content": SYNTHESIS_SYSTEM_PROMPT.format(topic=body.topic, sme_name=sme_name),
        },
        {
            "role": "user",
            "content": f"Interview transcript:\n{transcript}",
        },
    ]
    completion = ai.chat(messages, model=settings.model_sonnet)
    content_raw = completion.choices[0].message.content
    if not content_raw or not content_raw.strip():
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=error_detail("Model returned empty synthesis", "SYNTHESIS_EMPTY"),
        )
    content = content_raw.strip()

    embed_text = f"{body.topic}\n{content}"
    embedding = ai.embed(embed_text, settings=settings)
    row = db.insert_knowledge_entry(
        sme_id=sme_id,
        topic=body.topic,
        content=content,
        status="draft",
        source_interviews=list(body.interview_ids),
        embedding=embedding,
    )

    usage_dict = ai.to_usage_dict(completion, settings.usage_label_sonnet)
    return KnowledgeEntryResponse(
        entry_id=row["entry_id"],
        sme_id=row.get("sme_id"),
        topic=row["topic"],
        status=row["status"],
        content=row["content"],
        sources=SourcesBundle(
            interviews=list(body.interview_ids),
            materials=list(body.material_ids),
        ),
        created_at=row["created_at"],
        updated_at=row.get("updated_at"),
        usage=TokenUsage(**usage_dict),
    )


@router.get("/knowledge", response_model=KnowledgeListResponse)
def list_knowledge(
    status_filter: str | None = Query(None, alias="status"),
) -> KnowledgeListResponse:
    rows = db.list_knowledge_entries(status_filter)
    return KnowledgeListResponse(entries=[_row_to_public(r) for r in rows])


@router.get("/knowledge/{entry_id}", response_model=KnowledgeEntryPublic)
def get_knowledge(entry_id: str) -> KnowledgeEntryPublic:
    row = db.get_knowledge_entry(entry_id)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_detail("Knowledge entry not found", "KNOWLEDGE_NOT_FOUND"),
        )
    return _row_to_public(row)


@router.put("/knowledge/{entry_id}", response_model=KnowledgeEntryPublic)
def update_knowledge(entry_id: str, body: KnowledgeUpdateRequest) -> KnowledgeEntryPublic:
    row = db.get_knowledge_entry(entry_id)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_detail("Knowledge entry not found", "KNOWLEDGE_NOT_FOUND"),
        )
    st = row["status"]
    if st in ("approved", "rejected"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=error_detail(
                "Cannot update entry in the current status",
                "INVALID_STATE",
            ),
        )
    settings = get_settings()
    embed_text = f"{row['topic']}\n{body.content}"
    embedding = ai.embed(embed_text, settings=settings)
    updated = db.update_knowledge_content_and_embedding(
        entry_id,
        content=body.content,
        embedding=embedding,
        updated_at_iso=_now_z(),
    )
    return _row_to_public(updated)


@router.post("/knowledge/{entry_id}/approve", response_model=KnowledgeApproveResponse)
def approve_knowledge(entry_id: str) -> KnowledgeApproveResponse:
    row = db.get_knowledge_entry(entry_id)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_detail("Knowledge entry not found", "KNOWLEDGE_NOT_FOUND"),
        )
    st = row["status"]
    if st != "draft":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=error_detail(
                "Approve is only allowed when status is draft",
                "INVALID_TRANSITION",
            ),
        )
    db.update_knowledge_status(entry_id, "sme_approved")
    return KnowledgeApproveResponse(
        entry_id=entry_id,
        status="sme_approved",
        approved_at=_now_z(),
    )


@router.post("/knowledge/{entry_id}/admin-approve", response_model=KnowledgeAdminApproveResponse)
def admin_approve_knowledge(entry_id: str) -> KnowledgeAdminApproveResponse:
    row = db.get_knowledge_entry(entry_id)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_detail("Knowledge entry not found", "KNOWLEDGE_NOT_FOUND"),
        )
    st = row["status"]
    if st not in ("draft", "sme_approved"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=error_detail(
                "Admin-approve requires status draft or sme_approved",
                "INVALID_TRANSITION",
            ),
        )
    db.update_knowledge_status(entry_id, "approved")
    return KnowledgeAdminApproveResponse(
        entry_id=entry_id,
        status="approved",
        admin_approved_at=_now_z(),
    )


@router.post("/knowledge/{entry_id}/reject", response_model=KnowledgeRejectResponse)
def reject_knowledge(
    entry_id: str,
    body: KnowledgeRejectRequest = Body(default_factory=KnowledgeRejectRequest),
) -> KnowledgeRejectResponse:
    row = db.get_knowledge_entry(entry_id)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_detail("Knowledge entry not found", "KNOWLEDGE_NOT_FOUND"),
        )
    if row["status"] in ("approved", "rejected"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=error_detail(
                "Reject is not allowed for the current status",
                "INVALID_TRANSITION",
            ),
        )
    db.update_knowledge_status(entry_id, "rejected")
    return KnowledgeRejectResponse(
        entry_id=entry_id,
        status="rejected",
        rejected_at=_now_z(),
    )

