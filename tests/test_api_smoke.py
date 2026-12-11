"""API スモークテスト: ヘルス / ステートレス認証 / 認可ゲート / 骨格 501。"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from starlette.testclient import TestClient


def test_health(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_me_requires_auth(client: TestClient) -> None:
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthorized"


def test_me_with_valid_token(client: TestClient, make_token: Callable[..., str]) -> None:
    token = make_token()
    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["username"] == "alice"
    assert body["permissions"] == ["music.read"]


def test_library_forbidden_without_music_read(
    client: TestClient, make_token: Callable[..., str]
) -> None:
    token = make_token(permissions=())
    resp = client.get("/api/v1/sync", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "forbidden"


def test_admin_requires_admin_permission(
    client: TestClient, make_token: Callable[..., str]
) -> None:
    # 管理 API は music.admin が必要。music.read だけでは 403（require_admin が DB 前に弾く）。
    token = make_token()  # music.read のみ
    resp = client.post("/api/v1/admin/rescan", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "forbidden"


def test_admin_requires_auth(client: TestClient) -> None:
    resp = client.get("/api/v1/admin/accounts")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthorized"


def test_refuses_to_start_without_strong_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    # モジュール読み込み時にも create_app() が走るので、先に正しい鍵で読み込んでおく。
    monkeypatch.setenv("JWT_SECRET", "x" * 32)
    from app.config import get_settings

    get_settings.cache_clear()
    from app.api.app import create_app

    monkeypatch.setenv("JWT_SECRET", "short")
    get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="JWT_SECRET"):
            create_app()
    finally:
        get_settings.cache_clear()
