"""Health (public) and system maintenance routes (authenticated)."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter

import db
from schemas import HealthResponse, PurgeResponse, ResetResponse

health_router = APIRouter(tags=["health"])
admin_router = APIRouter(tags=["system"])


@health_router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="healthy",
        timestamp=datetime.now(tz=UTC).isoformat().replace("+00:00", "Z"),
    )


@admin_router.post("/system/purge", response_model=PurgeResponse)
def purge_all() -> PurgeResponse:
    db.purge_all_benchmark_data()
    return PurgeResponse(
        status="purged",
        message="All data has been deleted.",
    )


@admin_router.post("/system/reset", response_model=ResetResponse)
def reset_sessions() -> ResetResponse:
    db.reset_query_sessions_only()
    return ResetResponse(
        status="reset",
        message="Session context cleared. Knowledge base preserved.",
    )
