"""FastAPI entry: CORS, API key dependency; secure routes live under /api/v1."""

from __future__ import annotations

from fastapi import APIRouter, Depends, FastAPI, Security
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from config import get_settings
from routers import auth, interviews, knowledge, materials, query, smes, system


def verify_api_key(
    credentials: HTTPAuthorizationCredentials = Security(HTTPBearer(auto_error=True)),
) -> None:
    settings = get_settings()
    if credentials.credentials != settings.benchmark_api_key:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=401,
            detail={"error": "Invalid or missing API key", "code": "UNAUTHORIZED"},
        )


def build_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Project Thoth API", version="1.0.0")

    origins = [
        "http://localhost:3000", "http://127.0.0.1:3000",
        "http://localhost:3001", "http://127.0.0.1:3001",
    ]
    if settings.allowed_origin:
        origins.append(settings.allowed_origin.strip())

    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(system.health_router, prefix="/api/v1")
    app.include_router(auth.router, prefix="/api/v1")

    api_router = APIRouter(
        prefix="/api/v1",
        dependencies=[Depends(verify_api_key)],
    )
    api_router.include_router(smes.router)
    api_router.include_router(interviews.router)
    api_router.include_router(materials.router)
    api_router.include_router(knowledge.router)
    api_router.include_router(query.router)
    api_router.include_router(system.admin_router)
    app.include_router(api_router)

    return app


app = build_app()
