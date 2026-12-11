"""管理コンソール API: 認可ゲート・アカウント運用・rescan 配線。

DB を使わず、`get_account_admin_service` / `get_scanner_service` を偽実装で差し替えて検証する
（認可は require_admin が DB 前に効く。サービスロジックは in-memory リポジトリで確認）。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

import pytest
from app.api.deps import get_account_admin_service, get_scanner_service
from app.application.account_admin_service import AccountAdminService
from app.application.scanner_service import ScannerService
from app.domain.models import Account, ScanReport
from app.infrastructure.security.password_verifier import WerkzeugPasswordHasher
from fastapi import FastAPI
from starlette.testclient import TestClient

_ADMIN_PERMS = ("music.read", "music.admin")


class _FakeAccountRepo:
    """AccountAdminRepository の in-memory 実装（テスト用）。"""

    def __init__(self) -> None:
        self._by_name: dict[str, Account] = {}
        self._next_id = 1

    def find_by_username(self, username: str) -> Account | None:
        return self._by_name.get(username)

    def find_by_id(self, account_id: int) -> Account | None:
        return next((a for a in self._by_name.values() if a.id == account_id), None)

    def create(
        self,
        username: str,
        password_hash: str,
        display_name: str | None,
        permissions: tuple[str, ...],
    ) -> Account:
        account = Account(
            id=self._next_id,
            username=username,
            password_hash=password_hash,
            display_name=display_name,
            permissions=permissions,
            disabled=False,
        )
        self._next_id += 1
        self._by_name[username] = account
        return account

    def set_disabled(self, username: str, disabled: bool) -> Account | None:
        current = self._by_name.get(username)
        if current is None:
            return None
        updated = replace(current, disabled=disabled)
        self._by_name[username] = updated
        return updated

    def set_password(self, username: str, password_hash: str) -> Account | None:
        current = self._by_name.get(username)
        if current is None:
            return None
        updated = replace(current, password_hash=password_hash)
        self._by_name[username] = updated
        return updated

    def delete(self, username: str) -> bool:
        return self._by_name.pop(username, None) is not None

    def list_all(self) -> tuple[Account, ...]:
        return tuple(self._by_name[name] for name in sorted(self._by_name))


class _FakeScanner:
    def scan(self) -> ScanReport:
        return ScanReport(
            scanned=10, inserted=2, updated=1, skipped=7, deleted=0,
            artists=3, albums=4, roster_album_artists=0, album_artist_rewrites=0,
        )


@pytest.fixture
def repo() -> _FakeAccountRepo:
    fake = _FakeAccountRepo()
    fake.create("alice", WerkzeugPasswordHasher().hash("existing-pass"), "Alice", _ADMIN_PERMS)
    return fake


@pytest.fixture
def admin_client(
    app: FastAPI, repo: _FakeAccountRepo
) -> TestClient:
    app.dependency_overrides[get_account_admin_service] = lambda: AccountAdminService(
        repo, WerkzeugPasswordHasher()
    )
    app.dependency_overrides[get_scanner_service] = lambda: ScannerService(_FakeScanner())
    return TestClient(app)


def _auth(make_token: Callable[..., str], perms: tuple[str, ...] = _ADMIN_PERMS) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(permissions=perms)}"}


def test_list_accounts(
    admin_client: TestClient, make_token: Callable[..., str], repo: _FakeAccountRepo
) -> None:
    resp = admin_client.get("/api/v1/admin/accounts", headers=_auth(make_token))
    assert resp.status_code == 200
    body = resp.json()
    assert [a["username"] for a in body] == ["alice"]
    assert body[0]["permissions"] == list(_ADMIN_PERMS)


def test_list_accounts_forbidden_for_music_read_only(
    admin_client: TestClient, make_token: Callable[..., str]
) -> None:
    resp = admin_client.get("/api/v1/admin/accounts", headers=_auth(make_token, ("music.read",)))
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "forbidden"


def test_create_account_then_conflict(
    admin_client: TestClient, make_token: Callable[..., str]
) -> None:
    payload = {"username": "newuser", "password": "password123", "permissions": ["music.read"]}
    resp = admin_client.post("/api/v1/admin/accounts", json=payload, headers=_auth(make_token))
    assert resp.status_code == 201
    assert resp.json()["username"] == "newuser"

    dup = admin_client.post("/api/v1/admin/accounts", json=payload, headers=_auth(make_token))
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "username_exists"


def test_create_account_rejects_short_password(
    admin_client: TestClient, make_token: Callable[..., str]
) -> None:
    payload = {"username": "shorty", "password": "short"}
    resp = admin_client.post("/api/v1/admin/accounts", json=payload, headers=_auth(make_token))
    assert resp.status_code == 400  # pydantic 検証エラー → bad_request


def test_set_password_updates_hash(
    admin_client: TestClient, make_token: Callable[..., str], repo: _FakeAccountRepo
) -> None:
    before = repo.find_by_username("alice")
    assert before is not None
    resp = admin_client.put(
        "/api/v1/admin/accounts/alice/password",
        json={"new_password": "brand-new-pass"},
        headers=_auth(make_token),
    )
    assert resp.status_code == 200
    after = repo.find_by_username("alice")
    assert after is not None
    assert after.password_hash != before.password_hash
    assert WerkzeugPasswordHasher().verify(after.password_hash, "brand-new-pass")


def test_set_password_missing_user_404(
    admin_client: TestClient, make_token: Callable[..., str]
) -> None:
    resp = admin_client.put(
        "/api/v1/admin/accounts/ghost/password",
        json={"new_password": "brand-new-pass"},
        headers=_auth(make_token),
    )
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"


def test_disable_then_enable(
    admin_client: TestClient, make_token: Callable[..., str]
) -> None:
    off = admin_client.post("/api/v1/admin/accounts/alice/disable", headers=_auth(make_token))
    assert off.status_code == 200
    assert off.json()["disabled"] is True

    on = admin_client.post("/api/v1/admin/accounts/alice/enable", headers=_auth(make_token))
    assert on.status_code == 200
    assert on.json()["disabled"] is False


def test_delete_account_removes_it(
    admin_client: TestClient, make_token: Callable[..., str], repo: _FakeAccountRepo
) -> None:
    admin_client.post(
        "/api/v1/admin/accounts",
        json={"username": "victim", "password": "password123"},
        headers=_auth(make_token),
    )
    resp = admin_client.delete("/api/v1/admin/accounts/victim", headers=_auth(make_token))
    assert resp.status_code == 204
    assert repo.find_by_username("victim") is None


def test_delete_missing_user_404(
    admin_client: TestClient, make_token: Callable[..., str]
) -> None:
    resp = admin_client.delete("/api/v1/admin/accounts/ghost", headers=_auth(make_token))
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"


def test_delete_self_is_rejected(
    admin_client: TestClient, make_token: Callable[..., str], repo: _FakeAccountRepo
) -> None:
    # トークンの username は "alice"（自分自身）。削除は 400 で防ぐ。
    resp = admin_client.delete("/api/v1/admin/accounts/alice", headers=_auth(make_token))
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "cannot_delete_self"
    assert repo.find_by_username("alice") is not None  # 残っている


def test_rescan_wired_to_scanner(
    admin_client: TestClient, make_token: Callable[..., str]
) -> None:
    resp = admin_client.post("/api/v1/admin/rescan", headers=_auth(make_token))
    assert resp.status_code == 200
    body = resp.json()
    assert body["scanned"] == 10
    assert body["inserted"] == 2
    assert body["roster_album_artists"] == 0
