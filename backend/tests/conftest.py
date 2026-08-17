"""Shared fixtures for all tests."""

import os
import sys
import types
import uuid
from datetime import datetime, timezone

# Set required env vars before any module imports trigger pydantic-settings validation.
os.environ["OPENROUTER_API_KEY"] = "test-key"
os.environ["SUPABASE_URL"] = "https://test.supabase.co"
os.environ["SUPABASE_KEY"] = "test-supabase-key"
os.environ["BENCHMARK_API_KEY"] = "test-benchmark-key"

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from main import app


@pytest.fixture(autouse=True)
def mock_external_services(monkeypatch):
    """Keep unit tests deterministic and prevent network/database access."""
    import ai
    import db

    smes: dict[str, dict] = {}
    interviews: dict[str, dict] = {}
    turns: dict[str, list[dict]] = {}

    def now_z() -> str:
        return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    def insert_sme(**payload):
        sme_id = f"sme-{uuid.uuid4()}"
        row = {"sme_id": sme_id, "created_at": now_z(), **payload}
        smes[sme_id] = row
        return row

    def insert_interview(*, sme_id: str, topic: str):
        interview_id = f"int-{uuid.uuid4()}"
        row = {
            "interview_id": interview_id,
            "sme_id": sme_id,
            "topic": topic,
            "status": "active",
            "created_at": now_z(),
        }
        interviews[interview_id] = row
        turns[interview_id] = []
        return row

    def insert_turn(*, interview_id: str, turn_number: int, sme_response: str, agent_follow_up: str | None):
        row = {
            "turn_number": turn_number,
            "sme_response": sme_response,
            "agent_follow_up": agent_follow_up,
            "timestamp": now_z(),
        }
        turns.setdefault(interview_id, []).append(row)
        return row

    monkeypatch.setattr(db, "insert_sme", insert_sme)
    monkeypatch.setattr(db, "get_sme", lambda sme_id: smes.get(sme_id))
    monkeypatch.setattr(db, "list_smes", lambda: list(smes.values()))
    monkeypatch.setattr(db, "insert_interview", insert_interview)
    monkeypatch.setattr(db, "get_interview", lambda interview_id: interviews.get(interview_id))
    monkeypatch.setattr(db, "list_interviews_by_sme", lambda sme_id: [row for row in interviews.values() if row["sme_id"] == sme_id])
    monkeypatch.setattr(db, "list_turns", lambda interview_id: list(turns.get(interview_id, [])))
    monkeypatch.setattr(db, "next_turn_number", lambda interview_id: len(turns.get(interview_id, [])) + 1)
    monkeypatch.setattr(db, "insert_turn", insert_turn)
    monkeypatch.setattr(db, "update_interview_status", lambda interview_id, status: interviews[interview_id].update(status=status))
    monkeypatch.setattr(db, "get_query_session", lambda session_id: None)
    monkeypatch.setattr(db, "upsert_query_session", lambda *args, **kwargs: None)
    monkeypatch.setattr(db, "insert_query_log", lambda *args, **kwargs: None)
    monkeypatch.setattr(db, "count_approved_knowledge_entries", lambda: 0)

    completion = types.SimpleNamespace(
        choices=[types.SimpleNamespace(message=types.SimpleNamespace(content="What is one concrete example from your experience?"))],
        usage=types.SimpleNamespace(prompt_tokens=10, completion_tokens=8, total_tokens=18),
        model="test-model",
    )
    monkeypatch.setattr(ai, "chat", lambda *args, **kwargs: completion)
    monkeypatch.setattr(ai, "to_usage_dict", lambda *args, **kwargs: {
        "prompt_tokens": 10,
        "completion_tokens": 8,
        "total_tokens": 18,
        "model": "test-model",
    })


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def auth_headers():
    return {"Authorization": "Bearer test-benchmark-key"}


@pytest.fixture
def sample_sme(client, auth_headers):
    resp = client.post(
        "/api/v1/smes",
        json={
            "name": "Test Expert",
            "specialization": "Legal Compliance",
            "sub_areas": ["GDPR", "Contract Law"],
            "contact_email": "test@example.com",
        },
        headers=auth_headers,
    )
    assert resp.status_code == 201
    return resp.json()
