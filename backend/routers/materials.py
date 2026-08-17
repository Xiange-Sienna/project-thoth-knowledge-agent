"""Materials upload and retrieval (capability 3).

Accepts both:
- multipart/form-data  (benchmark spec format): file + title + description
- application/json     (legacy format):          filename + content
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status

import db
from schemas import (
    MaterialCreate,
    MaterialDetailResponse,
    MaterialListResponse,
    MaterialResponse,
    error_detail,
)

router = APIRouter(prefix="/smes", tags=["materials"])

ALLOWED_MIME = {"application/pdf", "text/plain", "text/markdown"}
MAX_SIZE = 10 * 1024 * 1024  # 10 MB


def _require_sme(sme_id: str) -> None:
    if not db.get_sme(sme_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_detail("SME not found", "SME_NOT_FOUND"),
        )


@router.post("/{sme_id}/materials", status_code=201)
async def upload_material(
    sme_id: str,
    request: Request,
) -> MaterialDetailResponse:
    _require_sme(sme_id)

    content_type = request.headers.get("content-type", "")

    if "multipart/form-data" in content_type:
        # ── Benchmark spec format: multipart/form-data ──────────────────────
        form = await request.form()
        file = form.get("file")
        title = form.get("title")

        if file is None or not hasattr(file, "read"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_detail("Missing 'file' field", "MISSING_FILE"),
            )
        if title is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_detail("Missing 'title' field", "MISSING_TITLE"),
            )

        # MIME check
        file_mime = getattr(file, "content_type", None) or "application/octet-stream"
        if file_mime not in ALLOWED_MIME:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_detail(
                    f"Unsupported file type: {file_mime}. Accepted: pdf, plain, markdown",
                    "UNSUPPORTED_FILE_TYPE",
                ),
            )

        raw = await file.read()
        if len(raw) > MAX_SIZE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_detail("File exceeds 10 MB limit", "FILE_TOO_LARGE"),
            )

        try:
            text_content = raw.decode("utf-8", errors="replace")
        except Exception:
            text_content = raw.decode("latin-1", errors="replace")

        filename = str(title)
        row = db.insert_material(sme_id=sme_id, filename=filename, content=text_content)
        return MaterialDetailResponse(**row)

    else:
        # ── Legacy JSON format ───────────────────────────────────────────────
        try:
            body_json = await request.json()
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_detail("Invalid JSON body", "INVALID_JSON"),
            )
        body = MaterialCreate(**body_json)
        row = db.insert_material(sme_id=sme_id, filename=body.filename, content=body.content)
        return MaterialDetailResponse(**row)


@router.get("/{sme_id}/materials", response_model=MaterialListResponse)
def list_materials(sme_id: str) -> MaterialListResponse:
    _require_sme(sme_id)
    rows = db.list_materials_by_sme(sme_id)
    return MaterialListResponse(materials=[MaterialResponse(**r) for r in rows])


@router.get("/{sme_id}/materials/{material_id}", response_model=MaterialDetailResponse)
def get_material(sme_id: str, material_id: str) -> MaterialDetailResponse:
    _require_sme(sme_id)
    row = db.get_material(material_id)
    if not row or row["sme_id"] != sme_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_detail("Material not found", "MATERIAL_NOT_FOUND"),
        )
    return MaterialDetailResponse(**row)
