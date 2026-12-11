"""AuthService の login/refresh/logout フローの単体テスト（契約 §2 セマンティクス）。

全ポートを fake で差し替え、分岐（401/403/429・display_name 補完・再発行）を検証する。
"""

from __future__ import annotations

import pytest
from app.application.auth_service import AuthService
from app.domain.errors import AuthError, ForbiddenError, RateLimitedError
from app.domain.models import AccessClaims, Account, IssuedAccess, RotatedTokens


class FakeAccountRepository:
    def __init__(self, account: Account | None) -> None:
        self._account = account

    def find_by_username(self, username: str) -> Account | None:
        return self._account

    def find_by_id(self, account_id: int) -> Account | None:
        return self._account


class FakePasswordVerifier:
    def __init__(self, result: bool) -> None:
        self._result = result

    def verify(self, stored: str, presented: str) -> bool:
        return self._result


class FakeAccessCodec:
    def issue(
        self, user_id: int, username: str, display_name: str, permissions: tuple[str, ...]
    ) -> IssuedAccess:
        self.last_display_name = display_name
        return IssuedAccess(token="access-jwt", expires_in=3600)

    def decode(self, token: str) -> AccessClaims:
        raise NotImplementedError  # login/refresh フローでは未使用


class FakeRefreshService:
    def __init__(self) -> None:
        self.revoked_token: str | None = None

    def issue(self, user_id: int, device_name: str | None) -> str:
        return "npr_new"

    def rotate(self, presented: str) -> RotatedTokens:
        return RotatedTokens(user_id=1, refresh_token="npr_rotated")

    def revoke_family_of(self, presented: str) -> None:
        self.revoked_token = presented


class FakeLimiter:
    def __init__(self, over_limit: bool = False) -> None:
        self._over_limit = over_limit
        self.records: list[tuple[str, str, bool]] = []

    def check(self, username: str, ip: str) -> None:
        if self._over_limit:
            raise RateLimitedError("too many", code="rate_limited")

    def record(self, username: str, ip: str, success: bool) -> None:
        self.records.append((username, ip, success))


_ACCOUNT = Account(
    id=1,
    username="alice",
    password_hash="hash",
    display_name="アリス",
    permissions=("music.read",),
    disabled=False,
)


def _service(
    *,
    account: Account | None = _ACCOUNT,
    password_ok: bool = True,
    over_limit: bool = False,
    refresh: FakeRefreshService | None = None,
    limiter: FakeLimiter | None = None,
) -> AuthService:
    return AuthService(
        accounts=FakeAccountRepository(account),
        passwords=FakePasswordVerifier(password_ok),
        access=FakeAccessCodec(),
        refresh=refresh or FakeRefreshService(),
        limiter=limiter or FakeLimiter(over_limit=over_limit),
    )


def test_login_success() -> None:
    limiter = FakeLimiter()
    result = _service(limiter=limiter).login("alice", "pw", "Pixel 9", "1.2.3.4")
    assert result.access_token == "access-jwt"
    assert result.refresh_token == "npr_new"
    assert result.expires_in == 3600
    assert result.user.username == "alice"
    assert result.user.display_name == "アリス"
    assert result.user.permissions == ("music.read",)
    assert limiter.records == [("alice", "1.2.3.4", True)]


def test_login_wrong_password_is_invalid_credentials_and_records_failure() -> None:
    limiter = FakeLimiter()
    with pytest.raises(AuthError) as exc:
        _service(password_ok=False, limiter=limiter).login("alice", "bad", None, "1.2.3.4")
    assert exc.value.code == "invalid_credentials"
    assert limiter.records == [("alice", "1.2.3.4", False)]


def test_login_unknown_account_is_invalid_credentials() -> None:
    # 未知アカウントは 401 invalid_credentials（会員行の概念が無いので 403 にはならない）
    with pytest.raises(AuthError) as exc:
        _service(account=None).login("ghost", "pw", None, "1.2.3.4")
    assert exc.value.code == "invalid_credentials"


def test_login_rate_limited() -> None:
    with pytest.raises(RateLimitedError):
        _service(over_limit=True).login("alice", "pw", None, "1.2.3.4")


def test_login_disabled_is_account_disabled() -> None:
    disabled = Account(
        id=1, username="alice", password_hash="hash", display_name=None,
        permissions=("music.read",), disabled=True,
    )
    with pytest.raises(ForbiddenError) as exc:
        _service(account=disabled).login("alice", "pw", None, "1.2.3.4")
    assert exc.value.code == "account_disabled"


def test_login_missing_permission_is_forbidden() -> None:
    no_perm = Account(
        id=1, username="alice", password_hash="hash", display_name=None,
        permissions=(), disabled=False,
    )
    with pytest.raises(ForbiddenError) as exc:
        _service(account=no_perm).login("alice", "pw", None, "1.2.3.4")
    assert exc.value.code == "forbidden"


def test_login_display_name_falls_back_to_username() -> None:
    no_name = Account(
        id=1, username="alice", password_hash="hash", display_name=None,
        permissions=("music.read",), disabled=False,
    )
    result = _service(account=no_name).login("alice", "pw", None, "1.2.3.4")
    assert result.user.display_name == "alice"


def test_refresh_success_reissues_access() -> None:
    result = _service().refresh("npr_old")
    assert result.access_token == "access-jwt"
    assert result.refresh_token == "npr_rotated"
    assert result.expires_in == 3600


def test_refresh_unknown_account_is_invalid_refresh() -> None:
    with pytest.raises(AuthError) as exc:
        _service(account=None).refresh("npr_old")
    assert exc.value.code == "invalid_refresh_token"


def test_refresh_disabled_is_account_disabled() -> None:
    disabled = Account(
        id=1, username="alice", password_hash="hash", display_name=None,
        permissions=("music.read",), disabled=True,
    )
    with pytest.raises(ForbiddenError) as exc:
        _service(account=disabled).refresh("npr_old")
    assert exc.value.code == "account_disabled"


def test_logout_revokes_presented_token() -> None:
    refresh = FakeRefreshService()
    _service(refresh=refresh).logout("npr_bye")
    assert refresh.revoked_token == "npr_bye"
