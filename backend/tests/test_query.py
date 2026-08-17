"""Tests for Cap 6 Q&A — grounded, ungrounded, and zero-knowledge branches."""

from __future__ import annotations

import types
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

AUTH = {"Authorization": "Bearer test-benchmark-key"}

FAKE_ENTRY = {
    "entry_id": "entry-1",
    "sme_id": "sme-1",
    "topic": "GDPR data breach",
    "content": "Under GDPR, breaches must be reported within 72 hours.",
    "distance": 0.2,
}

FAKE_SME = {
    "sme_id": "sme-1",
    "name": "Jane Expert",
    "specialization": "Legal Compliance",
    "sub_areas": ["GDPR", "Contract Law"],
    "contact_email": "jane@example.com",
    "created_at": "2026-01-01T00:00:00Z",
}

FAKE_COMPLETION = types.SimpleNamespace(
    choices=[types.SimpleNamespace(message=types.SimpleNamespace(content="Here is a grounded answer."))],
    usage=types.SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15),
    model="claude-sonnet-4.5",
)


def _mock_settings():
    s = MagicMock()
    s.query_top_k = 3
    s.query_max_distance = 0.4
    s.model_sonnet = "anthropic/claude-sonnet-4.5"
    s.model_haiku = "anthropic/claude-haiku-4.5"
    s.usage_label_sonnet = "claude-sonnet-4.5"
    s.usage_label_haiku = "claude-haiku-4.5"
    s.benchmark_api_key = "test-benchmark-key"
    s.supabase_url = "http://fake"
    s.supabase_key = "fake"
    s.openrouter_api_key = "fake"
    return s


def _usage_dict(label: str) -> dict:
    return {
        "prompt_tokens": 10,
        "completion_tokens": 5,
        "total_tokens": 15,
        "model": label,
    }


@pytest.fixture
def client():
    settings = _mock_settings()
    with (
        patch("config.get_settings", return_value=settings),
        patch("db.get_supabase"),
    ):
        from fastapi.testclient import TestClient
        import importlib, sys

        for mod in list(sys.modules):
            if mod.startswith(("routers", "db", "ai", "main", "config")):
                sys.modules.pop(mod, None)

        with (
            patch("config.get_settings", return_value=settings),
            patch("db.get_supabase"),
        ):
            from main import app
            yield TestClient(app)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestQueryGrounded:
    """Cap 6 — question answered from approved knowledge base."""

    def test_grounded_answer_returns_sources(self):
        settings = _mock_settings()
        with (
            patch("routers.query.get_settings", return_value=settings),
            patch("routers.query.db.get_query_session", return_value=None),
            patch("routers.query.db.count_approved_knowledge_entries", return_value=1),
            patch("routers.query.ai.embed", return_value=[0.1] * 1536),
            patch("routers.query.db.search_approved_knowledge", return_value=[FAKE_ENTRY]),
            patch("routers.query.db.get_sme", return_value=FAKE_SME),
            patch("routers.query.ai.chat", return_value=FAKE_COMPLETION),
            patch("routers.query.ai.to_usage_dict", return_value=_usage_dict("claude-sonnet-4.5")),
            patch("routers.query.db.insert_query_log"),
            patch("routers.query.db.upsert_query_session"),
        ):
            from routers.query import run_query
            from schemas import QueryRequest

            resp = run_query(QueryRequest(
                question="What is the GDPR breach notification deadline?",
                session_id="s1",
            ))

        assert resp.grounded is True
        assert len(resp.sources) == 1
        assert resp.sources[0].entry_id == "entry-1"
        assert resp.sources[0].sme_name == "Jane Expert"
        assert resp.response_type == "answer"

    def test_grounded_answer_has_disclaimer(self):
        settings = _mock_settings()
        with (
            patch("routers.query.get_settings", return_value=settings),
            patch("routers.query.db.get_query_session", return_value=None),
            patch("routers.query.db.count_approved_knowledge_entries", return_value=1),
            patch("routers.query.ai.embed", return_value=[0.1] * 1536),
            patch("routers.query.db.search_approved_knowledge", return_value=[FAKE_ENTRY]),
            patch("routers.query.db.get_sme", return_value=FAKE_SME),
            patch("routers.query.ai.chat", return_value=FAKE_COMPLETION),
            patch("routers.query.ai.to_usage_dict", return_value=_usage_dict("claude-sonnet-4.5")),
            patch("routers.query.db.insert_query_log"),
            patch("routers.query.db.upsert_query_session"),
        ):
            from routers.query import run_query
            from schemas import QueryRequest

            resp = run_query(QueryRequest(
                question="What is the GDPR breach notification deadline?",
                session_id="s2",
            ))

        assert resp.disclaimer is not None and len(resp.disclaimer) > 0


class TestQueryUngrounded:
    """Cap 6 — question with no matching knowledge entries."""

    def test_ungrounded_answer_has_no_sources(self):
        ungrounded_completion = types.SimpleNamespace(
            choices=[types.SimpleNamespace(message=types.SimpleNamespace(content="I don't know."))],
            usage=types.SimpleNamespace(prompt_tokens=8, completion_tokens=3, total_tokens=11),
            model="claude-haiku-4.5",
        )
        settings = _mock_settings()
        with (
            patch("routers.query.get_settings", return_value=settings),
            patch("routers.query.db.get_query_session", return_value=None),
            patch("routers.query.db.count_approved_knowledge_entries", return_value=1),
            patch("routers.query.ai.embed", return_value=[0.1] * 1536),
            patch("routers.query.db.search_approved_knowledge", return_value=[]),
            patch("routers.query.db.list_smes", return_value=[]),
            patch("routers.query.ai.chat", return_value=ungrounded_completion),
            patch("routers.query.ai.to_usage_dict", return_value=_usage_dict("claude-haiku-4.5")),
            patch("routers.query.db.insert_query_log"),
            patch("routers.query.db.upsert_query_session"),
        ):
            from routers.query import run_query
            from schemas import QueryRequest

            resp = run_query(QueryRequest(question="What is the weather today?", session_id="s3"))

        assert resp.grounded is False
        assert resp.sources == []
        assert resp.response_type == "routing"
        assert resp.routed_to and resp.routed_to[0]["type"] == "admin"


class TestQueryZeroKnowledge:
    """Cap 6 — knowledge base is empty."""

    def test_zero_knowledge_returns_canned_message(self):
        settings = _mock_settings()
        with (
            patch("routers.query.get_settings", return_value=settings),
            patch("routers.query.db.get_query_session", return_value=None),
            patch("routers.query.db.count_approved_knowledge_entries", return_value=0),
            patch("routers.query.db.insert_query_log"),
            patch("routers.query.db.upsert_query_session"),
        ):
            from routers.query import run_query, _ZERO_KNOWLEDGE_ANSWER
            from schemas import QueryRequest

            resp = run_query(QueryRequest(
                question="When is the filing deadline for an appeal?",
                session_id="s4",
            ))

        assert resp.grounded is False
        assert resp.sources == []
        assert resp.answer == _ZERO_KNOWLEDGE_ANSWER
        assert resp.usage is None
