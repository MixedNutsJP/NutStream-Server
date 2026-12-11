"""認証ルータ（契約 §2）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response

from app.api.deps import (
    get_auth_service,
    get_current_principal,
)
from app.application.auth_service import AuthService
from app.domain.models import AccessClaims
from app.mappers.account_mapper import to_user_out
from app.schemas.auth import (
    LoginRequest,
    LoginResponse,
    LogoutRequest,
    RefreshRequest,
    TokenResponse,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
def login(
    body: LoginRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> LoginResponse:
    ip = request.client.host if request.client else "unknown"
    result = service.login(body.username, body.password, body.device_name, ip)
    return LoginResponse(
        access_token=result.access_token,
        refresh_token=result.refresh_token,
        expires_in=result.expires_in,
        user=to_user_out(result.user),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    body: RefreshRequest,
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    result = service.refresh(body.refresh_token)
    return TokenResponse(
        access_token=result.access_token,
        refresh_token=result.refresh_token,
        expires_in=result.expires_in,
    )


@router.post("/logout", status_code=204)
def logout(
    body: LogoutRequest,
    service: AuthService = Depends(get_auth_service),
) -> Response:
    service.logout(body.refresh_token)
    return Response(status_code=204)


@router.get("/me", response_model=UserOut)
def me(principal: AccessClaims = Depends(get_current_principal)) -> UserOut:
    """アクセストークンの claims からそのまま返す（DB 参照なし）。"""
    return to_user_out(principal.to_current_user())
