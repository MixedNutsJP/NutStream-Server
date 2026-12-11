"""ログイン セッション発行の共通処理。

access(JWT) + refresh の発行と、アカウントの認可検査を1箇所に集約する（1責務）。
"""

from __future__ import annotations

from app.application.results import LoginResult
from app.domain.errors import ForbiddenError
from app.domain.models import Account, CurrentUser
from app.domain.ports import AccessTokenCodec, RefreshTokenService


def authorize_account(account: Account) -> None:
    """有効アカウントの認可を検査（契約 §2.2 の 403 セマンティクス）。"""
    if account.disabled:
        raise ForbiddenError("アカウントが停止されています", code="account_disabled")
    if not account.has("music.read"):
        raise ForbiddenError("音楽ライブラリの利用権がありません", code="forbidden")


def issue_login_session(
    access: AccessTokenCodec,
    refresh: RefreshTokenService,
    account: Account,
    device_name: str | None,
) -> LoginResult:
    """access + refresh を発行し LoginResult を組み立てる（display_name は username へフォールバック）。"""
    display_name = account.display_name or account.username
    issued = access.issue(account.id, account.username, display_name, account.permissions)
    refresh_token = refresh.issue(account.id, device_name)
    current = CurrentUser(
        id=account.id,
        username=account.username,
        display_name=display_name,
        permissions=account.permissions,
    )
    return LoginResult(
        access_token=issued.token,
        refresh_token=refresh_token,
        expires_in=issued.expires_in,
        user=current,
    )
