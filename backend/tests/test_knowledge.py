from __future__ import annotations

from copy import deepcopy

import pytest

import routers.knowledge as knowledge


@pytest.fixture()
def knowledge_store(monkeypatch):
    store = {
        "ke_1": {
            "entry_id": "ke_1",
            "sme_id": "sme_1",
            "topic": "Data Privacy",
            "status": "draft",
            "content": "draft content",
            "source_interviews": ["int_1"],
            "created_at": "2026-05-16T00:00:00Z",
            "updated_at": None,
        }
    }

    def get_entry(entry_id: str):
        row = store.get(entry_id)
        return deepcopy(row) if row else None

    def update_status(entry_id: str, status: str):
        store[entry_id]["status"] = status
        return deepcopy(store[entry_id])

    monkeypatch.setattr(knowledge.db, "get_knowledge_entry", get_entry)
    monkeypatch.setattr(knowledge.db, "update_knowledge_status", update_status)
    return store


def test_approve_then_admin_approve(client, auth_headers, knowledge_store):
    res = client.post("/api/v1/knowledge/ke_1/approve", headers=auth_headers)
    assert res.status_code == 200
    assert knowledge_store["ke_1"]["status"] == "sme_approved"

    res = client.post("/api/v1/knowledge/ke_1/admin-approve", headers=auth_headers)
    assert res.status_code == 200
    assert knowledge_store["ke_1"]["status"] == "approved"


def test_reject_draft_entry(client, auth_headers, knowledge_store):
    res = client.post(
        "/api/v1/knowledge/ke_1/reject",
        json={"reason": "not needed"},
        headers=auth_headers,
    )
    assert res.status_code == 200
    assert knowledge_store["ke_1"]["status"] == "rejected"


def test_reject_approved_entry_is_blocked(client, auth_headers, knowledge_store):
    knowledge_store["ke_1"]["status"] = "approved"
    res = client.post(
        "/api/v1/knowledge/ke_1/reject",
        json={"reason": "too late"},
        headers=auth_headers,
    )
    assert res.status_code == 409
    assert res.json()["detail"]["code"] == "INVALID_TRANSITION"
