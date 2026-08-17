"""Interviews: nested under /smes, turns and detail under /interviews."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

import ai
import db
from config import get_settings
from prompts import INTERVIEW_SYSTEM_PROMPT
from schemas import (
    InterviewCreate,
    InterviewCreateResponse,
    InterviewDetailResponse,
    InterviewListResponse,
    InterviewSummary,
    InterviewTurnItem,
    TurnCreate,
    TurnResponse,
    TokenUsage,
    error_detail,
)

router = APIRouter(tags=["interviews"])

_COMPLETION_MARK = "[INTERVIEW COMPLETE]"


def _interview_summary(row: dict) -> InterviewSummary:
    return InterviewSummary(
        interview_id=row["interview_id"],
        topic=row["topic"],
        status=row["status"],
        created_at=row["created_at"],
    )


@router.get("/smes/{sme_id}/interviews", response_model=InterviewListResponse)
def list_interviews_for_sme(sme_id: str) -> InterviewListResponse:
    if not db.get_sme(sme_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_detail("SME not found", "SME_NOT_FOUND"),
        )
    rows = db.list_interviews_by_sme(sme_id)
    return InterviewListResponse(interviews=[_interview_summary(r) for r in rows])


@router.post("/smes/{sme_id}/interviews", response_model=InterviewCreateResponse, status_code=status.HTTP_201_CREATED)
def create_interview(sme_id: str, body: InterviewCreate) -> InterviewCreateResponse:
    if not db.get_sme(sme_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_detail("SME not found", "SME_NOT_FOUND"),
        )
    row = db.insert_interview(sme_id=sme_id, topic=body.topic)
    return InterviewCreateResponse(
        interview_id=row["interview_id"],
        sme_id=row["sme_id"],
        topic=row["topic"],
        status=row["status"],
        created_at=row["created_at"],
    )


@router.post("/interviews/{interview_id}/turns", response_model=TurnResponse)
def post_turn(interview_id: str, body: TurnCreate) -> TurnResponse:
    interview = db.get_interview(interview_id)
    if not interview:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_detail("Interview not found", "INTERVIEW_NOT_FOUND"),
        )
    if interview.get("status") == "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=error_detail("Interview is already completed", "INTERVIEW_COMPLETED"),
        )

    settings = get_settings()
    sme = db.get_sme(interview["sme_id"])
    sme_name = sme["name"] if sme else "Unknown"

    prior = db.list_turns(interview_id)
    system = INTERVIEW_SYSTEM_PROMPT.format(topic=interview["topic"], sme_name=sme_name)
    messages: list[dict[str, str]] = [{"role": "system", "content": system}]
    for t in prior:
        messages.append({"role": "user", "content": t["sme_response"]})
        if t.get("agent_follow_up"):
            messages.append({"role": "assistant", "content": t["agent_follow_up"]})
    messages.append({"role": "user", "content": body.sme_response + "\n\n[REMINDER: Your reply must be in English only.]"})

    completion = ai.chat(messages, model=settings.model_sonnet)
    raw_follow = (completion.choices[0].message.content or "").strip()
    complete = _COMPLETION_MARK in raw_follow

    if complete:
        clean_text = raw_follow.replace(_COMPLETION_MARK, "").strip()
        agent_follow_up: str | None = clean_text if clean_text else "Thank you for your responses. The interview is now complete."
        db.update_interview_status(interview_id, "completed")
    else:
        agent_follow_up = raw_follow

    turn_no = db.next_turn_number(interview_id)
    row = db.insert_turn(
        interview_id=interview_id,
        turn_number=turn_no,
        sme_response=body.sme_response,
        agent_follow_up=agent_follow_up,
    )
    usage_dict = ai.to_usage_dict(completion, settings.usage_label_sonnet)
    return TurnResponse(
        turn_number=row["turn_number"],
        sme_response=row["sme_response"],
        agent_follow_up=row.get("agent_follow_up"),
        timestamp=row["timestamp"],
        usage=TokenUsage(**usage_dict),
    )


@router.get("/interviews/{interview_id}", response_model=InterviewDetailResponse)
def get_interview_detail(interview_id: str) -> InterviewDetailResponse:
    interview = db.get_interview(interview_id)
    if not interview:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_detail("Interview not found", "INTERVIEW_NOT_FOUND"),
        )
    turns = db.list_turns(interview_id)
    items = [
        InterviewTurnItem(
            turn_number=t["turn_number"],
            sme_response=t["sme_response"],
            agent_follow_up=t.get("agent_follow_up"),
            timestamp=t["timestamp"],
        )
        for t in turns
    ]
    return InterviewDetailResponse(
        interview_id=interview["interview_id"],
        sme_id=interview["sme_id"],
        topic=interview["topic"],
        status=interview["status"],
        turns=items,
    )
