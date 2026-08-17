"""Tests for Cap 7: Clarifying Follow-ups."""

import uuid


def _query(client, auth_headers, question: str, session_id: str | None = None):
    if session_id is None:
        session_id = str(uuid.uuid4())
    resp = client.post(
        "/api/v1/query",
        json={"question": question, "session_id": session_id},
        headers=auth_headers,
    )
    return resp, session_id


def test_short_question_returns_clarification(client, auth_headers):
    """A question with fewer than 4 words should return response_type 'clarification'."""
    resp, _ = _query(client, auth_headers, "What is it")
    assert resp.status_code == 200
    data = resp.json()
    assert data["response_type"] == "clarification"
    assert len(data["answer"]) > 0


def test_very_short_question_returns_clarification(client, auth_headers):
    """A one-word question should return response_type 'clarification'."""
    resp, _ = _query(client, auth_headers, "help")
    assert resp.status_code == 200
    assert resp.json()["response_type"] == "clarification"


def test_ambiguous_phrase_returns_clarification(client, auth_headers):
    """A question starting with an ambiguous pronoun should return 'clarification'."""
    resp, _ = _query(client, auth_headers, "it is broken now")
    assert resp.status_code == 200
    assert resp.json()["response_type"] == "clarification"


def test_normal_question_does_not_return_clarification(client, auth_headers):
    """A clear, specific question with 4+ words should NOT return 'clarification'."""
    resp, _ = _query(
        client,
        auth_headers,
        "What is the GDPR data breach notification deadline for companies?",
    )
    assert resp.status_code == 200
    # May be 'answer' or 'routing' — anything but 'clarification'
    assert resp.json()["response_type"] != "clarification"


def test_clarification_response_has_no_sources(client, auth_headers):
    """Clarification responses should have empty sources and grounded=False."""
    resp, _ = _query(client, auth_headers, "what is that")
    assert resp.status_code == 200
    data = resp.json()
    if data["response_type"] == "clarification":
        assert data["grounded"] is False
        assert data["sources"] == []
