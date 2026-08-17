"""Tests for Cap 8 Routing & Escalation."""

from __future__ import annotations

import types
from unittest.mock import MagicMock, patch

import pytest


AUTH = {"Authorization": "Bearer test-benchmark-key"}

LEGAL_SME = {
    "sme_id": "sme-legal",
    "name": "Jane Legal",
    "specialization": "Legal Compliance",
    "sub_areas": ["GDPR", "Contract Law", "Employment Law"],
    "contact_email": "jane@example.com",
    "created_at": "2026-01-01T00:00:00Z",
}

TECH_SME = {
    "sme_id": "sme-tech",
    "name": "Bob Tech",
    "specialization": "Software Engineering",
    "sub_areas": ["Python", "APIs", "Cloud Infrastructure"],
    "contact_email": "bob@example.com",
    "created_at": "2026-01-01T00:00:00Z",
}


def _mock_settings():
    s = MagicMock()
    s.query_top_k = 3
    s.query_max_distance = 0.4
    s.model_sonnet = "anthropic/claude-sonnet-4.5"
    s.model_haiku = "anthropic/claude-haiku-4.5"
    s.usage_label_haiku = "claude-haiku-4.5"
    s.benchmark_api_key = "test-benchmark-key"
    return s


class TestRouting:
    """Cap 8 — questions routed to SMEs when knowledge base has no match."""

    def test_routes_when_question_matches_sub_area(self):
        """Question mentioning a registered sub-area triggers routing."""
        settings = _mock_settings()
        with (
            patch("routers.query.get_settings", return_value=settings),
            patch("routers.query.db.get_query_session", return_value=None),
            patch("routers.query.db.count_approved_knowledge_entries", return_value=1),
            patch("routers.query.ai.embed", return_value=[0.1] * 1536),
            patch("routers.query.db.search_approved_knowledge", return_value=[]),
            patch("routers.query.db.list_smes", return_value=[LEGAL_SME, TECH_SME]),
        ):
            from routers.query import run_query
            from schemas import QueryRequest

            resp = run_query(QueryRequest(question="I need help with GDPR compliance.", session_id="r1"))

        assert resp.response_type == "routing"
        assert resp.grounded is False
        assert resp.sources == []
        assert resp.routed_to is not None
        assert len(resp.routed_to) >= 1

    def test_routes_when_question_matches_specialization(self):
        """Question matching the SME specialization keyword triggers routing."""
        settings = _mock_settings()
        with (
            patch("routers.query.get_settings", return_value=settings),
            patch("routers.query.db.get_query_session", return_value=None),
            patch("routers.query.db.count_approved_knowledge_entries", return_value=1),
            patch("routers.query.ai.embed", return_value=[0.1] * 1536),
            patch("routers.query.db.search_approved_knowledge", return_value=[]),
            patch("routers.query.db.list_smes", return_value=[LEGAL_SME, TECH_SME]),
        ):
            from routers.query import run_query
            from schemas import QueryRequest

            resp = run_query(QueryRequest(question="Who handles legal compliance questions?", session_id="r2"))

        assert resp.response_type == "routing"
        assert resp.routed_to is not None

    def test_routed_to_has_required_fields(self):
        """Each entry in routed_to must have sme_name, specialization, and reason."""
        settings = _mock_settings()
        with (
            patch("routers.query.get_settings", return_value=settings),
            patch("routers.query.db.get_query_session", return_value=None),
            patch("routers.query.db.count_approved_knowledge_entries", return_value=1),
            patch("routers.query.ai.embed", return_value=[0.1] * 1536),
            patch("routers.query.db.search_approved_knowledge", return_value=[]),
            patch("routers.query.db.list_smes", return_value=[LEGAL_SME]),
        ):
            from routers.query import run_query
            from schemas import QueryRequest

            resp = run_query(QueryRequest(question="GDPR breach notification rules?", session_id="r3"))

        assert resp.routed_to is not None
        for entry in resp.routed_to:
            assert "sme_name" in entry
            assert "specialization" in entry
            assert "reason" in entry

    def test_routes_to_correct_sme_by_sub_area(self):
        """Routes to the SME whose sub-area matches, not an unrelated one."""
        settings = _mock_settings()
        with (
            patch("routers.query.get_settings", return_value=settings),
            patch("routers.query.db.get_query_session", return_value=None),
            patch("routers.query.db.count_approved_knowledge_entries", return_value=1),
            patch("routers.query.ai.embed", return_value=[0.1] * 1536),
            patch("routers.query.db.search_approved_knowledge", return_value=[]),
            patch("routers.query.db.list_smes", return_value=[LEGAL_SME, TECH_SME]),
        ):
            from routers.query import run_query
            from schemas import QueryRequest

            resp = run_query(QueryRequest(question="How do Python APIs work?", session_id="r4"))

        assert resp.response_type == "routing"
        names = [e["sme_name"] for e in (resp.routed_to or [])]
        assert "Bob Tech" in names
        assert "Jane Legal" not in names

    def test_no_sme_match_escalates_to_admin(self):
        """When no SME matches, the final product safely escalates to an admin."""
        haiku_completion = types.SimpleNamespace(
            choices=[types.SimpleNamespace(message=types.SimpleNamespace(content="I'm not sure."))],
            usage=types.SimpleNamespace(prompt_tokens=5, completion_tokens=3, total_tokens=8),
            model="claude-haiku-4.5",
        )
        settings = _mock_settings()
        with (
            patch("routers.query.get_settings", return_value=settings),
            patch("routers.query.db.get_query_session", return_value=None),
            patch("routers.query.db.count_approved_knowledge_entries", return_value=1),
            patch("routers.query.ai.embed", return_value=[0.1] * 1536),
            patch("routers.query.db.search_approved_knowledge", return_value=[]),
            patch("routers.query.db.list_smes", return_value=[LEGAL_SME, TECH_SME]),
            patch("routers.query.ai.chat", return_value=haiku_completion),
            patch("routers.query.ai.to_usage_dict", return_value={
                "prompt_tokens": 5, "completion_tokens": 3,
                "total_tokens": 8, "model": "claude-haiku-4.5",
            }),
            patch("routers.query.db.insert_query_log"),
            patch("routers.query.db.upsert_query_session"),
        ):
            from routers.query import run_query
            from schemas import QueryRequest

            resp = run_query(QueryRequest(question="What is the best pizza topping?", session_id="r5"))

        assert resp.response_type == "routing"
        assert resp.routed_to and resp.routed_to[0]["type"] == "admin"

    def test_routing_answer_names_the_sme(self):
        """The routing answer text mentions the target SME's name."""
        settings = _mock_settings()
        with (
            patch("routers.query.get_settings", return_value=settings),
            patch("routers.query.db.get_query_session", return_value=None),
            patch("routers.query.db.count_approved_knowledge_entries", return_value=1),
            patch("routers.query.ai.embed", return_value=[0.1] * 1536),
            patch("routers.query.db.search_approved_knowledge", return_value=[]),
            patch("routers.query.db.list_smes", return_value=[LEGAL_SME]),
        ):
            from routers.query import run_query
            from schemas import QueryRequest

            resp = run_query(QueryRequest(question="Employment Law contract dispute.", session_id="r6"))

        assert "Jane Legal" in resp.answer
