"""Supabase client and table/RPC helpers (SME, interviews, knowledge, sessions, logs, pgvector)."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from supabase import Client, create_client

from config import get_settings

# Expected DB function for semantic search (run once in Supabase SQL editor):
#
# create or replace function public.match_approved_knowledge(
#   query_embedding vector(1536),
#   match_count int default 3,
#   max_distance float default 0.4
# )
# returns table (
#   entry_id text,
#   sme_id text,
#   topic text,
#   content text,
#   distance double precision
# )
# language sql
# stable
# as $$
#   select
#     ke.entry_id,
#     ke.sme_id,
#     ke.topic,
#     ke.content,
#     (ke.embedding <=> query_embedding)::double precision as distance
#   from knowledge_entries ke
#   where ke.status = 'approved'
#     and ke.embedding is not null
#     and (ke.embedding <=> query_embedding) <= max_distance
#   order by ke.embedding <=> query_embedding
#   limit match_count;
# $$;


@lru_cache
def get_supabase() -> Client:
    s = get_settings()
    return create_client(s.supabase_url, s.supabase_key)


def _sb() -> Client:
    return get_supabase()


# --- SME --------------------------------------------------------------------
def list_smes() -> list[dict[str, Any]]:
    res = _sb().table("smes").select("*").order("created_at").execute()
    return list(res.data or [])


def get_sme(sme_id: str) -> dict[str, Any] | None:
    res = _sb().table("smes").select("*").eq("sme_id", sme_id).limit(1).execute()
    rows = res.data or []
    return rows[0] if rows else None


def insert_sme(
    *,
    name: str,
    specialization: str,
    sub_areas: list[str],
    contact_email: str,
) -> dict[str, Any]:
    payload = {
        "name": name,
        "specialization": specialization,
        "sub_areas": sub_areas,
        "contact_email": contact_email,
    }
    res = _sb().table("smes").insert(payload).execute()
    rows = res.data or []
    if not rows:
        raise RuntimeError("insert_sme returned no row")
    return rows[0]


# --- Interviews -------------------------------------------------------------
def list_interviews_by_sme(sme_id: str) -> list[dict[str, Any]]:
    res = (
        _sb()
        .table("interviews")
        .select("interview_id,topic,status,created_at")
        .eq("sme_id", sme_id)
        .order("created_at")
        .execute()
    )
    return list(res.data or [])


def insert_interview(*, sme_id: str, topic: str) -> dict[str, Any]:
    payload = {"sme_id": sme_id, "topic": topic, "status": "in_progress"}
    res = _sb().table("interviews").insert(payload).execute()
    rows = res.data or []
    if not rows:
        raise RuntimeError("insert_interview returned no row")
    return rows[0]


def get_interview(interview_id: str) -> dict[str, Any] | None:
    res = (
        _sb().table("interviews").select("*").eq("interview_id", interview_id).limit(1).execute()
    )
    rows = res.data or []
    return rows[0] if rows else None


def update_interview_status(interview_id: str, status: str) -> None:
    _sb().table("interviews").update({"status": status}).eq("interview_id", interview_id).execute()


def list_turns(interview_id: str) -> list[dict[str, Any]]:
    res = (
        _sb()
        .table("interview_turns")
        .select("turn_number,sme_response,agent_follow_up,timestamp")
        .eq("interview_id", interview_id)
        .order("turn_number")
        .execute()
    )
    return list(res.data or [])


def next_turn_number(interview_id: str) -> int:
    res = (
        _sb()
        .table("interview_turns")
        .select("turn_number")
        .eq("interview_id", interview_id)
        .order("turn_number", desc=True)
        .limit(1)
        .execute()
    )
    rows = res.data or []
    if not rows:
        return 1
    return int(rows[0]["turn_number"]) + 1


def insert_turn(
    *,
    interview_id: str,
    turn_number: int,
    sme_response: str,
    agent_follow_up: str | None,
) -> dict[str, Any]:
    payload = {
        "interview_id": interview_id,
        "turn_number": turn_number,
        "sme_response": sme_response,
        "agent_follow_up": agent_follow_up,
    }
    res = _sb().table("interview_turns").insert(payload).execute()
    rows = res.data or []
    if not rows:
        raise RuntimeError("insert_turn returned no row")
    return rows[0]


def fetch_turns_text_for_interviews(interview_ids: list[str]) -> str:
    """Concatenate transcripts for synthesis context."""
    parts: list[str] = []
    for iid in interview_ids:
        turns = list_turns(iid)
        parts.append(f"### Interview {iid}\n")
        for t in turns:
            parts.append(f"Turn {t['turn_number']} — SME: {t['sme_response']}\n")
            if t.get("agent_follow_up"):
                parts.append(f"Agent: {t['agent_follow_up']}\n")
    return "\n".join(parts)


# --- Knowledge --------------------------------------------------------------
def count_approved_knowledge_entries() -> int:
    res = (
        _sb()
        .table("knowledge_entries")
        .select("entry_id", count="exact")
        .eq("status", "approved")
        .limit(1)
        .execute()
    )
    # supabase-py 2: count on response
    c = getattr(res, "count", None)
    if c is not None:
        return int(c)
    return len(res.data or [])


def search_approved_knowledge(
    query_embedding: list[float],
    *,
    match_count: int,
    max_distance: float,
) -> list[dict[str, Any]]:
    """Call Postgres RPC match_approved_knowledge (pgvector cosine distance)."""
    res = _sb().rpc(
        "match_approved_knowledge",
        {
            "query_embedding": query_embedding,
            "match_count": match_count,
            "max_distance": max_distance,
        },
    ).execute()
    return list(res.data or [])


def list_knowledge_entries(status: str | None = None) -> list[dict[str, Any]]:
    q = _sb().table("knowledge_entries").select("*")
    if status:
        q = q.eq("status", status)
    res = q.order("created_at").execute()
    return list(res.data or [])


def get_knowledge_entry(entry_id: str) -> dict[str, Any] | None:
    res = _sb().table("knowledge_entries").select("*").eq("entry_id", entry_id).limit(1).execute()
    rows = res.data or []
    return rows[0] if rows else None


def insert_knowledge_entry(
    *,
    sme_id: str | None,
    topic: str,
    content: str,
    status: str,
    source_interviews: list[str],
    embedding: list[float],
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "topic": topic,
        "content": content,
        "status": status,
        "source_interviews": source_interviews,
        "embedding": embedding,
    }
    if sme_id is not None:
        payload["sme_id"] = sme_id
    res = _sb().table("knowledge_entries").insert(payload).execute()
    rows = res.data or []
    if not rows:
        raise RuntimeError("insert_knowledge_entry returned no row")
    return rows[0]


def update_knowledge_content_and_embedding(
    entry_id: str,
    *,
    content: str,
    embedding: list[float],
    updated_at_iso: str,
) -> dict[str, Any]:
    payload = {"content": content, "embedding": embedding, "updated_at": updated_at_iso}
    _sb().table("knowledge_entries").update(payload).eq("entry_id", entry_id).execute()
    row = get_knowledge_entry(entry_id)
    if not row:
        raise RuntimeError("update_knowledge_content returned no row")
    return row


def update_knowledge_status(entry_id: str, status: str) -> dict[str, Any]:
    _sb().table("knowledge_entries").update({"status": status}).eq("entry_id", entry_id).execute()
    row = get_knowledge_entry(entry_id)
    if not row:
        raise RuntimeError("update_knowledge_status returned no row")
    return row


# --- Query sessions & logs --------------------------------------------------
def get_query_session(session_id: str) -> dict[str, Any] | None:
    res = _sb().table("query_sessions").select("*").eq("session_id", session_id).limit(1).execute()
    rows = res.data or []
    return rows[0] if rows else None


def upsert_query_session(session_id: str, history: list[dict[str, Any]]) -> dict[str, Any]:
    payload = {"session_id": session_id, "history": history}
    res = (
        _sb()
        .table("query_sessions")
        .upsert(payload, on_conflict="session_id")
        .execute()
    )
    rows = res.data or []
    if not rows:
        raise RuntimeError("upsert_query_session returned no row")
    return rows[0]


def insert_query_log(
    *,
    session_id: str,
    question: str,
    answer: str,
    grounded: bool,
    prompt_tokens: int,
    completion_tokens: int,
    total_tokens: int,
    model: str,
) -> None:
    payload = {
        "session_id": session_id,
        "question": question,
        "answer": answer,
        "grounded": grounded,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
        "model": model,
    }
    _sb().table("query_logs").insert(payload).execute()


# --- Materials --------------------------------------------------------------
def insert_material(*, sme_id: str, filename: str, content: str) -> dict[str, Any]:
    payload = {"sme_id": sme_id, "filename": filename, "content": content, "status": "processed"}
    res = _sb().table("materials").insert(payload).execute()
    rows = res.data or []
    if not rows:
        raise RuntimeError("insert_material returned no row")
    return rows[0]


def list_materials_by_sme(sme_id: str) -> list[dict[str, Any]]:
    res = (
        _sb()
        .table("materials")
        .select("material_id,sme_id,filename,status,created_at")
        .eq("sme_id", sme_id)
        .order("created_at")
        .execute()
    )
    return list(res.data or [])


def get_material(material_id: str) -> dict[str, Any] | None:
    res = (
        _sb().table("materials").select("*").eq("material_id", material_id).limit(1).execute()
    )
    rows = res.data or []
    return rows[0] if rows else None


# --- System -----------------------------------------------------------------
_PURGE_SENTINEL = "1900-01-01T00:00:00+00:00"

PURGE_TABLE_ORDER = (
    "query_logs",
    "query_sessions",
    "knowledge_entries",
    "interview_turns",
    "interviews",
    "smes",
)


def purge_all_benchmark_data() -> None:
    """Delete rows from all benchmark tables (dependency order)."""
    sb = _sb()
    for table in PURGE_TABLE_ORDER:
        sb.table(table).delete().neq("created_at", _PURGE_SENTINEL).execute()


def reset_query_sessions_only() -> None:
    sb = _sb()
    sb.table("query_sessions").delete().neq("session_id", "").execute()


def clear_cached_supabase_client() -> None:
    """Test hook: invalidate cached Client after purge in same process."""
    get_supabase.cache_clear()
