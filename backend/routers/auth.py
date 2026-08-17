"""Simple role-based authentication with preset accounts."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status

from schemas import LoginRequest, LoginResponse, error_detail

router = APIRouter(prefix="/auth", tags=["auth"])

_ACCOUNTS: dict[str, dict[str, str]] = {
    "sme@thoth.com":   {"password": "sme123",   "role": "sme"},
    "admin@thoth.com": {"password": "admin123",  "role": "admin"},
    "user@thoth.com":  {"password": "user123",   "role": "user"},
}


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest) -> LoginResponse:
    account = _ACCOUNTS.get(body.email)
    if not account or account["password"] != body.password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=error_detail("Invalid credentials", "UNAUTHORIZED"),
        )
    return LoginResponse(role=account["role"], email=body.email, token="demo-token")
