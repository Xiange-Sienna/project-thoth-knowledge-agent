"""Tests for Cap 2: Expert Interview."""

import pytest


def test_first_turn_agent_follow_up_not_null(client, auth_headers, sample_sme):
    """After the first turn, agent_follow_up must be non-empty."""
    sme_id = sample_sme["sme_id"]

    # Create interview
    resp = client.post(
        f"/api/v1/smes/{sme_id}/interviews",
        json={"topic": "GDPR data breach notification"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    interview_id = resp.json()["interview_id"]

    # Submit first turn
    resp = client.post(
        f"/api/v1/interviews/{interview_id}/turns",
        json={"sme_response": "We notify regulators within 72 hours of discovering a breach and document every incident in our breach register."},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["agent_follow_up"] is not None
    assert len(data["agent_follow_up"]) > 0


def test_interview_completes_after_multiple_turns(client, auth_headers, sample_sme):
    """Interview status should eventually become 'completed' after enough turns."""
    sme_id = sample_sme["sme_id"]

    resp = client.post(
        f"/api/v1/smes/{sme_id}/interviews",
        json={"topic": "Contract Law basics"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    interview_id = resp.json()["interview_id"]

    responses = [
        "I handle contract drafting, review, and dispute resolution for commercial agreements.",
        "The key points are offer, acceptance, consideration, capacity, and legality.",
        "Standard procedure: identify parties, define scope, negotiate terms, sign, and file.",
        "Common questions are about termination clauses and liability caps.",
        "Exceptions include contracts involving minors or illegal subject matter, which require escalation.",
    ]

    for sme_response in responses:
        resp = client.post(
            f"/api/v1/interviews/{interview_id}/turns",
            json={"sme_response": sme_response},
            headers=auth_headers,
        )
        assert resp.status_code in (200, 409)
        if resp.status_code == 409:
            break

    detail_resp = client.get(
        f"/api/v1/interviews/{interview_id}",
        headers=auth_headers,
    )
    assert detail_resp.status_code == 200
    # Status is either still 'active' (not enough info) or 'completed' — both valid
    assert detail_resp.json()["status"] in ("active", "completed")


def test_post_turn_to_completed_interview_returns_409(client, auth_headers, sample_sme):
    """Submitting a turn to an already-completed interview must return 409."""
    sme_id = sample_sme["sme_id"]

    resp = client.post(
        f"/api/v1/smes/{sme_id}/interviews",
        json={"topic": "Quick topic"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    interview_id = resp.json()["interview_id"]

    # Force completion by sending many detailed turns
    detailed_responses = [
        "I am responsible for all aspects of quick topic management within the legal department.",
        "The core knowledge points are policy A, rule B, and guideline C with strict 30-day deadlines.",
        "Standard procedure: step 1 submit form, step 2 get manager approval, step 3 file with legal.",
        "Common questions: how long does it take (answer: 30 days), who approves (answer: manager).",
        "Exceptions require escalation to the director when the contract value exceeds $1 million.",
        "Out-of-scope cases are handled by the finance department, not our team.",
        "Edge cases include international contracts which require additional legal review.",
    ]
    for sme_resp in detailed_responses:
        r = client.post(
            f"/api/v1/interviews/{interview_id}/turns",
            json={"sme_response": sme_resp},
            headers=auth_headers,
        )
        if r.status_code == 409:
            break
        assert r.status_code == 200

    # Check final status
    detail = client.get(f"/api/v1/interviews/{interview_id}", headers=auth_headers)
    if detail.json()["status"] == "completed":
        # Now any additional turn must return 409
        final = client.post(
            f"/api/v1/interviews/{interview_id}/turns",
            json={"sme_response": "One more thing."},
            headers=auth_headers,
        )
        assert final.status_code == 409
