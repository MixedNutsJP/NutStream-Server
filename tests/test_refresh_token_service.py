"""リフレッシュ ローテーション・再利用検知の単体テスト。

永続化は in-memory の fake で置き換え、ロジック（ローテーション/再利用/失効/期限）を検証する。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from app.domain.errors import AuthError
from app.domain.models import RefreshTokenRecord
from app.infrastructure.security.refresh_token_service import OpaqueRefreshTokenService, _hash


@dataclass
class _Row:
    id: int
    user_id: int
    family_id: UUID
    device_name: str | None
    token_hash: str
    used_at: datetime | None
    revoked: bool
    expires_at: datetime


class FakeRefreshRepo:
    def __init__(self) -> None:
        self.rows: dict[int, _Row] = {}
        self._next_id = 1

    def add(
        self,
        token_hash: str,
        user_id: int,
        family_id: UUID,
        device_name: str | None,
        expires_at: datetime,
    ) -> int:
        row_id = self._next_id
        self._next_id += 1
        self.rows[row_id] = _Row(
            id=row_id,
            user_id=user_id,
            family_id=family_id,
            device_name=device_name,
            token_hash=token_hash,
            used_at=None,
            revoked=False,
            expires_at=expires_at,
        )
        return row_id

    def find_by_hash(self, token_hash: str) -> RefreshTokenRecord | None:
        for row in self.rows.values():
            if row.token_hash == token_hash:
                return RefreshTokenRecord(
                    id=row.id,
                    user_id=row.user_id,
                    family_id=row.family_id,
                    device_name=row.device_name,
                    used_at=row.used_at,
                    revoked=row.revoked,
                    expires_at=row.expires_at,
                )
        return None

    def mark_used(self, token_id: int, replaced_by: int) -> None:
        self.rows[token_id].used_at = datetime.now(UTC)

    def revoke_family(self, family_id: UUID) -> None:
        for row in self.rows.values():
            if row.family_id == family_id:
                row.revoked = True


def _service(repo: FakeRefreshRepo) -> OpaqueRefreshTokenService:
    return OpaqueRefreshTokenService(repo, ttl_days=90, token_prefix="npr_")


def test_issue_has_prefix_and_is_stored() -> None:
    repo = FakeRefreshRepo()
    token = _service(repo).issue(user_id=1, device_name="Pixel 9")
    assert token.startswith("npr_")
    assert len(repo.rows) == 1


def test_rotate_returns_new_token_and_marks_old_used() -> None:
    repo = FakeRefreshRepo()
    service = _service(repo)
    first = service.issue(user_id=7, device_name=None)
    rotated = service.rotate(first)
    assert rotated.user_id == 7
    assert rotated.refresh_token != first
    assert repo.rows[1].used_at is not None  # 旧トークンは使用済み


def test_reuse_detection_revokes_whole_family() -> None:
    repo = FakeRefreshRepo()
    service = _service(repo)
    first = service.issue(user_id=1, device_name=None)
    second = service.rotate(first).refresh_token
    # 使用済みの first を再提示 → 再利用検知で family 一括失効 + 401
    with pytest.raises(AuthError):
        service.rotate(first)
    # 同 family の second も無効化されている
    with pytest.raises(AuthError):
        service.rotate(second)


def test_rotate_unknown_token_raises() -> None:
    with pytest.raises(AuthError):
        _service(FakeRefreshRepo()).rotate("npr_does-not-exist")


def test_rotate_expired_token_raises() -> None:
    repo = FakeRefreshRepo()
    past = datetime.now(UTC) - timedelta(days=1)
    repo.add(_hash("npr_expired"), user_id=1, family_id=uuid4(), device_name=None, expires_at=past)
    with pytest.raises(AuthError):
        _service(repo).rotate("npr_expired")


def test_logout_revokes_family_idempotently() -> None:
    repo = FakeRefreshRepo()
    service = _service(repo)
    token = service.issue(user_id=1, device_name=None)
    service.revoke_family_of(token)
    assert repo.rows[1].revoked is True
    # 無効トークンでも例外なし（冪等）
    service.revoke_family_of("npr_unknown")
