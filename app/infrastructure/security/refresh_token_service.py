"""不透明リフレッシュ トークン（DB 保持・ローテーション・再利用検知）。

生トークンは保存せず sha256 ハッシュのみ照合する。永続化は `RefreshTokenRepository` に委譲し、
本クラスはローテーション/再利用検知のロジックに専念する（単体テスト可能に保つ）。
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.domain.errors import AuthError
from app.domain.models import RotatedTokens
from app.domain.ports import RefreshTokenRepository, RefreshTokenService

_INVALID = "invalid_refresh_token"
_TOKEN_BYTES = 32


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class OpaqueRefreshTokenService(RefreshTokenService):
    def __init__(self, repo: RefreshTokenRepository, ttl_days: int, token_prefix: str) -> None:
        self._repo = repo
        self._ttl_days = ttl_days
        self._token_prefix = token_prefix

    def _generate(self) -> str:
        return f"{self._token_prefix}{secrets.token_urlsafe(_TOKEN_BYTES)}"

    def _expiry(self) -> datetime:
        return datetime.now(UTC) + timedelta(days=self._ttl_days)

    def issue(self, user_id: int, device_name: str | None) -> str:
        raw = self._generate()
        self._repo.add(_hash(raw), user_id, uuid4(), device_name, self._expiry())
        return raw

    def rotate(self, presented: str) -> RotatedTokens:
        record = self._repo.find_by_hash(_hash(presented))
        if record is None:
            raise AuthError("リフレッシュトークンが無効です", code=_INVALID)
        # 再利用検知: 使用済み or 失効済みトークンの提示は family ごと一括失効する。
        if record.revoked or record.used_at is not None:
            self._repo.revoke_family(record.family_id)
            raise AuthError("リフレッシュトークンが再利用されました", code=_INVALID)
        if record.expires_at <= datetime.now(UTC):
            raise AuthError("リフレッシュトークンの期限が切れています", code=_INVALID)

        new_raw = self._generate()
        new_id = self._repo.add(
            _hash(new_raw), record.user_id, record.family_id, record.device_name, self._expiry()
        )
        self._repo.mark_used(record.id, new_id)
        return RotatedTokens(user_id=record.user_id, refresh_token=new_raw)

    def revoke_family_of(self, presented: str) -> None:
        record = self._repo.find_by_hash(_hash(presented))
        if record is not None:  # 冪等: 無効トークンでも何もせず成功扱い
            self._repo.revoke_family(record.family_id)
