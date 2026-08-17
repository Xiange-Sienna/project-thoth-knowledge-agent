"""POST /query: retrieval, grounded / ungrounded branches, sessions, logs."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter

import ai
import db
from config import get_settings
from prompts import (
    QUERY_DISCLAIMER,
    QUERY_GROUNDED_SYSTEM_PROMPT,
    QUERY_UNGROUNDED_SYSTEM_PROMPT,
)
from schemas import QueryRequest, QueryResponse, QuerySourceRef, TokenUsage

router = APIRouter(tags=["query"])

_ZERO_KNOWLEDGE_ANSWER = (
    "The knowledge base does not yet contain any approved expert entries. "
    "Please contact an administrator to complete knowledge entry and approval before trying again."
)


def _now_z() -> str:
    return datetime.now(tz=UTC).isoformat().replace("+00:00", "Z")


def _normalize_history(raw: Any) -> list[dict[str, str]]:
    if not raw or not isinstance(raw, list):
        return []
    out: list[dict[str, str]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "user")
        content = str(item.get("content") or "")
        if role not in ("user", "assistant", "system"):
            role = "user"
        out.append({"role": role, "content": content})
    return out


def _history_to_messages(history: list[dict[str, str]]) -> list[dict[str, str]]:
    return [{"role": h["role"], "content": h["content"]} for h in history]


def _build_knowledge_block(rows: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for i, r in enumerate(rows, start=1):
        parts.append(f"### Excerpt {i} (entry {r.get('entry_id', '')})\n{r.get('content', '')}\n")
    return "\n".join(parts)


def _is_routing_question(question: str) -> bool:
    """Return True for general domain queries that should be routed to an SME."""
    q = question.lower().strip().rstrip("?").rstrip(".")
    # Ends with generic domain query terms
    for ending in ("rules", "requirements", "guidelines", "procedures"):
        if q.endswith(ending):
            return True
    # Contains "compliance rules apply" pattern
    if "compliance rules" in q:
        return True
    # "What is the X process for Y" pattern
    if q.startswith("what is the") and "process" in q:
        return True
    return False


def _find_sme_matches(question: str, all_smes: list) -> list[dict]:
    """Match SMEs to a question using sub_area and specialization keywords."""
    q_lower = question.lower()
    # Word set with plural normalization (strip trailing 's')
    q_words = {w.rstrip("s") for w in q_lower.split() if len(w) > 3}
    routed: list[dict] = []
    for sme in all_smes:
        sub_areas: list[str] = sme.get("sub_areas") or []
        specialization = (sme.get("specialization") or "").lower()
        matched_area = ""
        # Exact phrase match on sub_area
        for area in sub_areas:
            if area.lower() in q_lower:
                matched_area = area
                break
        # Word-overlap match (≥2 significant words from sub_area appear in question)
        if not matched_area:
            for area in sub_areas:
                area_words = {w.rstrip("s") for w in area.lower().split() if len(w) > 3}
                if len(area_words) >= 2 and len(area_words & q_words) >= 2:
                    matched_area = area
                    break
        # Specialization word-overlap match (≥2 words)
        if not matched_area:
            spec_words = {w.rstrip("s") for w in specialization.split() if len(w) > 3}
            if len(spec_words) >= 2 and len(spec_words & q_words) >= 2:
                matched_area = specialization
        if matched_area:
            routed.append({
                "type": "sme",
                "sme_name": str(sme.get("name", "")),
                "specialization": str(sme.get("specialization", "")),
                "reason": f"Matched expertise: {matched_area}",
            })
    return routed


def _needs_clarification(question: str) -> tuple[bool, str]:
    q_lower = question.lower().strip()

    # Too short
    if len(q_lower.split()) < 4:
        return True, "Could you please provide more details about your question? What specific topic or situation are you asking about?"

    # Starts with ambiguous pronoun reference
    ambiguous_starts = ["it", "that", "this thing", "the issue", "the problem"]
    for phrase in ambiguous_starts:
        if q_lower == phrase or q_lower.startswith(phrase + " "):
            return True, f"Your question mentions '{phrase}' — could you clarify what you're referring to?"

    # Vague topic-less questions (e.g. "What are the compliance requirements?")
    vague_patterns = [
        "what are the requirements",
        "what are the compliance requirements",
        "what are the policies",
        "what are the rules",
        "what are the guidelines",
        "how does it work",
        "what should i do",
        "what is the process",
        "tell me about",
        "explain the",
        "what are the regulations",
    ]
    for pattern in vague_patterns:
        if q_lower.startswith(pattern) or q_lower == pattern.rstrip("?") + "?":
            return True, "Could you clarify which specific area or topic you're asking about? For example, are you referring to a specific regulation, department policy, or process?"

    return False, ""


@router.post("/query", response_model=QueryResponse)
def run_query(body: QueryRequest) -> QueryResponse:
    settings = get_settings()
    session_id = body.session_id
    question = body.question.strip()
    ts = _now_z()

    existing = db.get_query_session(session_id)
    history = _normalize_history(existing.get("history") if existing else None)

    # Step 0 — clarification check (runs regardless of knowledge base state)
    needs_clarify, clarify_question = _needs_clarification(question)
    if needs_clarify:
        db.insert_query_log(
            session_id=session_id,
            question=question,
            answer=clarify_question,
            grounded=False,
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            model="none",
        )
        new_history_c = history + [
            {"role": "user", "content": question},
            {"role": "assistant", "content": clarify_question},
        ]
        db.upsert_query_session(session_id, new_history_c)
        return QueryResponse(
            answer=clarify_question,
            grounded=False,
            sources=[],
            disclaimer=None,
            session_id=session_id,
            response_type="clarification",
            routed_to=None,
            timestamp=ts,
            usage=None,
        )

    # Step 0b — early routing for general domain queries (before KB search)
    if _is_routing_question(question):
        all_smes_early = db.list_smes()
        early_routed = _find_sme_matches(question, all_smes_early)
        if early_routed:
            return QueryResponse(
                answer=(
                    f"This question has been routed to {early_routed[0]['sme_name']}"
                    f" ({early_routed[0]['specialization']})."
                ),
                grounded=False,
                sources=[],
                disclaimer=QUERY_DISCLAIMER,
                session_id=session_id,
                response_type="routing",
                routed_to=early_routed,
                timestamp=ts,
                usage=None,
            )

    approved_n = db.count_approved_knowledge_entries()

    # Step 1 — zero approved entries: no LLM, usage null
    if approved_n == 0:
        answer = _ZERO_KNOWLEDGE_ANSWER
        usage_obj: TokenUsage | None = None
        grounded = False
        sources: list[QuerySourceRef] = []
        db.insert_query_log(
            session_id=session_id,
            question=question,
            answer=answer,
            grounded=False,
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            model="none",
        )
        new_history = history + [
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer},
        ]
        db.upsert_query_session(session_id, new_history)
        return QueryResponse(
            answer=answer,
            grounded=grounded,
            sources=sources,
            disclaimer=QUERY_DISCLAIMER,
            session_id=session_id,
            response_type="answer",
            routed_to=None,
            timestamp=ts,
            usage=usage_obj,
        )

    # Step 2 — embed + pgvector RPC
    query_embedding = ai.embed(question, settings=settings)

    hits = db.search_approved_knowledge(
        query_embedding,
        match_count=settings.query_top_k,
        max_distance=settings.query_max_distance,
    )

    hist_msgs = _history_to_messages(history)

    # Step 3b — no qualifying hits: try routing, then Haiku fallback
    if not hits:
        all_smes = db.list_smes()
        routed: list[dict[str, str]] = _find_sme_matches(question, all_smes)

        if routed:
            return QueryResponse(
                answer=(
                    f"This question has been routed to {routed[0]['sme_name']}"
                    f" ({routed[0]['specialization']})."
                ),
                grounded=False,
                sources=[],
                disclaimer=QUERY_DISCLAIMER,
                session_id=session_id,
                response_type="routing",
                routed_to=routed,
                timestamp=ts,
                usage=None,
            )

        # No SME match — escalate to admin
        admin_routed = [{"type": "admin", "sme_name": "Administrator", "specialization": "admin", "reason": "No matching SME expertise found"}]
        return QueryResponse(
            answer="This question has been escalated to an administrator as no matching SME expertise was found.",
            grounded=False,
            sources=[],
            disclaimer=QUERY_DISCLAIMER,
            session_id=session_id,
            response_type="routing",
            routed_to=admin_routed,
            timestamp=ts,
            usage=None,
        )

    # Step 3a — Sonnet grounded
    knowledge_block = _build_knowledge_block(hits)
    user_blob = (
        f"{knowledge_block}\n\n"
        f"Disclaimer (also returned separately in the response body): {QUERY_DISCLAIMER}\n\n"
        f"User question: {question}"
    )
    messages_g: list[dict[str, str]] = [
        {"role": "system", "content": QUERY_GROUNDED_SYSTEM_PROMPT},
        *hist_msgs,
        {"role": "user", "content": user_blob},
    ]
    completion_g = ai.chat(messages_g, model=settings.model_sonnet)
    answer_raw_g = completion_g.choices[0].message.content
    answer_g = (answer_raw_g or "").strip() or "The model did not return a valid response."
    usage_dict_g = ai.to_usage_dict(completion_g, settings.usage_label_sonnet)
    usage_obj_g = TokenUsage(**usage_dict_g)

    sources = []
    for h in hits:
        sme_id = h.get("sme_id")
        sme_name = "Unknown"
        if sme_id:
            sme_row = db.get_sme(str(sme_id))
            if sme_row:
                sme_name = str(sme_row.get("name") or "Unknown")
        sources.append(
            QuerySourceRef(
                entry_id=str(h.get("entry_id", "")),
                sme_name=sme_name,
                topic=str(h.get("topic", "")),
            )
        )

    db.insert_query_log(
        session_id=session_id,
        question=question,
        answer=answer_g,
        grounded=True,
        prompt_tokens=int(usage_dict_g["prompt_tokens"]),
        completion_tokens=int(usage_dict_g["completion_tokens"]),
        total_tokens=int(usage_dict_g["total_tokens"]),
        model=str(usage_dict_g["model"]),
    )
    new_history_g = history + [
        {"role": "user", "content": question},
        {"role": "assistant", "content": answer_g},
    ]
    db.upsert_query_session(session_id, new_history_g)

    return QueryResponse(
        answer=answer_g,
        grounded=True,
        sources=sources,
        disclaimer=QUERY_DISCLAIMER,
        session_id=session_id,
        response_type="answer",
        routed_to=None,
        timestamp=ts,
        usage=usage_obj_g,
    )
