"""管理ルータ（アカウント運用 + 差分再スキャン）。

全エンドポイントは `require_admin`（`music.admin`）配下。契約（04）対象外の純追加で、
到達は LAN 限定の内部リスナーのみ（公開経路では nginx が 404 で遮断）。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response

from app import events
from app.api.deps import (
    get_account_admin_service,
    get_scanner_service,
    require_admin,
)
from app.application.account_admin_service import AccountAdminService
from app.application.scanner_service import ScannerService
from app.domain.errors import BadRequestError
from app.domain.models import AccessClaims
from app.mappers.admin_mapper import to_admin_account_out, to_rescan_response
from app.schemas.admin import (
    AdminAccountOut,
    CreateAccountRequest,
    RescanResponse,
    SetPasswordRequest,
)

router = APIRouter(prefix="/admin", tags=["admin"])

_DEFAULT_PERMISSIONS = ("music.read",)


@router.get("/accounts", response_model=list[AdminAccountOut])
def list_accounts(
    _principal: AccessClaims = Depends(require_admin),
    service: AccountAdminService = Depends(get_account_admin_service),
) -> list[AdminAccountOut]:
    return [to_admin_account_out(a) for a in service.list_accounts()]


@router.post("/accounts", response_model=AdminAccountOut, status_code=201)
def create_account(
    body: CreateAccountRequest,
    principal: AccessClaims = Depends(require_admin),
    service: AccountAdminService = Depends(get_account_admin_service),
) -> AdminAccountOut:
    permissions = tuple(body.permissions) if body.permissions else _DEFAULT_PERMISSIONS
    account = service.create_account(body.username, body.password, body.display_name, permissions)
    events.admin_account(principal.username, "account_create", account.username)
    return to_admin_account_out(account)


@router.put("/accounts/{username}/password", response_model=AdminAccountOut)
def set_password(
    username: str,
    body: SetPasswordRequest,
    principal: AccessClaims = Depends(require_admin),
    service: AccountAdminService = Depends(get_account_admin_service),
) -> AdminAccountOut:
    account = service.set_password(username, body.new_password)
    events.admin_account(principal.username, "account_password", username)
    return to_admin_account_out(account)


@router.post("/accounts/{username}/disable", response_model=AdminAccountOut)
def disable_account(
    username: str,
    principal: AccessClaims = Depends(require_admin),
    service: AccountAdminService = Depends(get_account_admin_service),
) -> AdminAccountOut:
    account = service.set_disabled(username, True)
    events.admin_account(principal.username, "account_disable", username)
    return to_admin_account_out(account)


@router.post("/accounts/{username}/enable", response_model=AdminAccountOut)
def enable_account(
    username: str,
    principal: AccessClaims = Depends(require_admin),
    service: AccountAdminService = Depends(get_account_admin_service),
) -> AdminAccountOut:
    account = service.set_disabled(username, False)
    events.admin_account(principal.username, "account_enable", username)
    return to_admin_account_out(account)


@router.delete("/accounts/{username}", status_code=204)
def delete_account(
    username: str,
    principal: AccessClaims = Depends(require_admin),
    service: AccountAdminService = Depends(get_account_admin_service),
) -> Response:
    """アカウントを削除（停止とは別機能）。自分自身の削除は 400 で防ぐ。"""
    if username == principal.username:
        raise BadRequestError("自分自身のアカウントは削除できません", code="cannot_delete_self")
    service.delete_account(username)  # 不在は NotFoundError(404)
    events.admin_account(principal.username, "account_delete", username)
    return Response(status_code=204)


@router.post("/rescan", response_model=RescanResponse)
def rescan(
    principal: AccessClaims = Depends(require_admin),
    service: ScannerService = Depends(get_scanner_service),
) -> RescanResponse:
    report = service.rescan()
    events.admin_rescan(
        principal.username, report.scanned, report.inserted, report.updated, report.deleted
    )
    return to_rescan_response(report)
