"""SME profiles: POST/GET /smes, GET /smes/{sme_id}."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

import db
from schemas import SMEListResponse, SMECreate, SMEResponse, error_detail

router = APIRouter(prefix="/smes", tags=["smes"])


def _sme_row_to_response(row: dict) -> SMEResponse:
    return SMEResponse(
        sme_id=row["sme_id"],
        name=row["name"],
        specialization=row["specialization"],
        sub_areas=list(row["sub_areas"] or []),
        contact_email=row["contact_email"],
        created_at=row["created_at"],
    )


@router.post("", response_model=SMEResponse, status_code=status.HTTP_201_CREATED)
def create_sme(body: SMECreate) -> SMEResponse:
    row = db.insert_sme(
        name=body.name,
        specialization=body.specialization,
        sub_areas=body.sub_areas,
        contact_email=str(body.contact_email),
    )
    return _sme_row_to_response(row)


@router.get("", response_model=SMEListResponse)
def list_smes() -> SMEListResponse:
    rows = db.list_smes()
    return SMEListResponse(smes=[_sme_row_to_response(r) for r in rows])


@router.get("/{sme_id}", response_model=SMEResponse)
def get_sme(sme_id: str) -> SMEResponse:
    row = db.get_sme(sme_id)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=error_detail("SME not found", "SME_NOT_FOUND"),
        )
    return _sme_row_to_response(row)
