"""テスト用フィクスチャ（TestClient と JWT 発行）。"""

from __future__ import annotations

from collections.abc import Callable, Iterator

import pytest
from fastapi import FastAPI
from starlette.testclient import TestClient

TEST_SECRET = "nutstream-test-secret-key-0123456789abcdef"  # 32byte 以上（HS256 推奨長）


@pytest.fixture
def app(monkeypatch: pytest.MonkeyPatch) -> Iterator[FastAPI]:
    monkeypatch.setenv("JWT_SECRET", TEST_SECRET)
    from app.config import get_settings

    get_settings.cache_clear()
    from app.api.app import create_app

    yield create_app()
    get_settings.cache_clear()


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def make_token() -> Callable[..., str]:
    """テスト秘密鍵で署名したアクセストークンを作る。"""
    from app.infrastructure.security.jwt_codec import JwtAccessTokenCodec

    codec = JwtAccessTokenCodec(secret=TEST_SECRET, algorithm="HS256", ttl_seconds=3600)

    def _make(
        permissions: tuple[str, ...] = ("music.read",),
        user_id: int = 1,
        username: str = "alice",
        display_name: str = "alice",
    ) -> str:
        return codec.issue(user_id, username, display_name, permissions).token

    return _make
