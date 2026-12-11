"""認証ユースケース（login/refresh/logout/me）。

認証・認可は `accounts` で完結する。契約 §2 のセマンティクス
（401 invalid_credentials / 403 account_disabled / 403 forbidden / 429 rate_limited）を実現する。
"""

from __future__ import annotations

from app import events
from app.application.results import LoginResult, TokenResult
from app.application.session_issue import authorize_account, issue_login_session
from app.domain.errors import AuthError
from app.domain.models import AccessClaims, CurrentUser
from app.domain.ports import (
    AccessTokenCodec,
    AccountRepository,
    LoginRateLimiter,
    PasswordVerifier,
    RefreshTokenService,
)


class AuthService:
    """認証・トークン発行の調停。"""

    def __init__(
        self,
        accounts: AccountRepository,
        passwords: PasswordVerifier,
        access: AccessTokenCodec,
        refresh: RefreshTokenService,
        limiter: LoginRateLimiter,
    ) -> None:
        self._accounts = accounts
        self._passwords = passwords
        self._access = access
        self._refresh = refresh
        self._limiter = limiter

    def login(
        self, username: str, password: str, device_name: str | None, ip: str
    ) -> LoginResult:
        self._limiter.check(username, ip)  # 超過なら RateLimitedError(429)
        account = self._accounts.find_by_username(username)
        if account is None or not self._passwords.verify(account.password_hash, password):
            # 不在とパスワード不一致を区別しない（契約 §2.2）。
            self._limiter.record(username, ip, success=False)
            events.login_failure(username, ip)
            raise AuthError("認証に失敗しました", code="invalid_credentials")

        authorize_account(account)
        self._limiter.record(username, ip, success=True)
        events.login_success(account.username, ip)

        return issue_login_session(self._access, self._refresh, account, device_name)

    def refresh(self, refresh_token: str) -> TokenResult:
        rotated = self._refresh.rotate(refresh_token)  # 無効/再利用は AuthError
        account = self._accounts.find_by_id(rotated.user_id)
        if account is None:
            raise AuthError("リフレッシュトークンが無効です", code="invalid_refresh_token")

        authorize_account(account)
        events.token_refresh(account.username)
        display_name = account.display_name or account.username
        access = self._access.issue(
            account.id, account.username, display_name, account.permissions
        )
        return TokenResult(
            access_token=access.token,
            refresh_token=rotated.refresh_token,
            expires_in=access.expires_in,
        )

    def logout(self, refresh_token: str) -> None:
        self._refresh.revoke_family_of(refresh_token)  # 冪等
        events.logout()

    def me(self, claims: AccessClaims) -> CurrentUser:
        """ステートレス: claims からそのまま復元する（DB 参照なし）。"""
        return claims.to_current_user()
