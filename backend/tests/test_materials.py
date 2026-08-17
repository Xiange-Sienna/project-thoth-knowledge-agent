"""Tests for materials endpoints under /api/v1/smes/{sme_id}/materials."""

from unittest.mock import patch

from fastapi.testclient import TestClient

from main import build_app

AUTH = {"Authorization": "Bearer test-benchmark-key"}

SME_ID = "00000000-0000-0000-0000-000000000001"
MATERIAL_ID = "00000000-0000-0000-0000-000000000002"

FAKE_SME = {"sme_id": SME_ID, "name": "Test SME"}
FAKE_MATERIAL = {
    "material_id": MATERIAL_ID,
    "sme_id": SME_ID,
    "filename": "report.txt",
    "content": "Legal analysis content.",
    "status": "processed",
    "created_at": "2026-01-01T00:00:00+00:00",
}
FAKE_MATERIAL_SUMMARY = {
    "material_id": MATERIAL_ID,
    "sme_id": SME_ID,
    "filename": "report.txt",
    "status": "processed",
    "created_at": "2026-01-01T00:00:00+00:00",
}


def _client() -> TestClient:
    return TestClient(build_app())


def test_upload_material_returns_201_with_material_id_and_status():
    with patch("routers.materials.db.get_sme", return_value=FAKE_SME), \
         patch("routers.materials.db.insert_material", return_value=FAKE_MATERIAL):
        res = _client().post(
            f"/api/v1/smes/{SME_ID}/materials",
            json={"filename": "report.txt", "content": "Legal analysis content."},
            headers=AUTH,
        )
    assert res.status_code == 201
    data = res.json()
    assert data["material_id"] == MATERIAL_ID
    assert data["status"] == "processed"
    assert data["filename"] == "report.txt"


def test_list_materials_returns_all_sme_materials():
    with patch("routers.materials.db.get_sme", return_value=FAKE_SME), \
         patch("routers.materials.db.list_materials_by_sme", return_value=[FAKE_MATERIAL_SUMMARY]):
        res = _client().get(f"/api/v1/smes/{SME_ID}/materials", headers=AUTH)
    assert res.status_code == 200
    data = res.json()
    assert len(data["materials"]) == 1
    assert data["materials"][0]["material_id"] == MATERIAL_ID


def test_upload_to_nonexistent_sme_returns_404():
    with patch("routers.materials.db.get_sme", return_value=None):
        res = _client().post(
            "/api/v1/smes/nonexistent-id/materials",
            json={"filename": "x.txt", "content": "content"},
            headers=AUTH,
        )
    assert res.status_code == 404
    assert res.json()["detail"]["code"] == "SME_NOT_FOUND"


def test_get_material_returns_content():
    with patch("routers.materials.db.get_sme", return_value=FAKE_SME), \
         patch("routers.materials.db.get_material", return_value=FAKE_MATERIAL):
        res = _client().get(
            f"/api/v1/smes/{SME_ID}/materials/{MATERIAL_ID}",
            headers=AUTH,
        )
    assert res.status_code == 200
    data = res.json()
    assert data["content"] == "Legal analysis content."
    assert data["status"] == "processed"
