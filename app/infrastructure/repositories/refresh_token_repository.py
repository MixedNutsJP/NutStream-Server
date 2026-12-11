"""refresh_tokens の永続化（ローテーション・再利用検知の状態）。"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.domain.models import RefreshTokenRecord
from app.domain.ports import RefreshTokenRepository
from app.infrastructure.db.models import RefreshTokenRow


class SqlRefreshTokenRepository(RefreshTokenRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(
        self,
        token_hash: str,
        user_id: int,
        family_id: UUID,
        device_name: str | None,
        expires_at: datetime,
    ) -> int:
        row = RefreshTokenRow(
            user_id=user_id,
            family_id=family_id,
            token_hash=token_hash,
            device_name=device_name,
            expires_at=expires_at,
        )
        self._session.add(row)
        self._session.flush()  # id を採番する（コミットはリクエスト境界で）
        return row.id

    def find_by_hash(self, token_hash: str) -> RefreshTokenRecord | None:
        row = self._session.scalar(
            select(RefreshTokenRow).where(RefreshTokenRow.token_hash == token_hash)
        )
        if row is None:
            return None
        return RefreshTokenRecord(
            id=row.id,
            user_id=row.user_id,
            family_id=row.family_id,
            device_name=row.device_name,
            used_at=row.used_at,
            revoked=row.revoked,
            expires_at=row.expires_at,
        )

    def mark_used(self, token_id: int, replaced_by: int) -> None:
        self._session.execute(
            update(RefreshTokenRow)
            .where(RefreshTokenRow.id == token_id)
            .values(used_at=datetime.now(UTC), replaced_by=replaced_by)
        )

    def revoke_family(self, family_id: UUID) -> None:
        self._session.execute(
            update(RefreshTokenRow)
            .where(RefreshTokenRow.family_id == family_id)
            .values(revoked=True)
        )
        self._session.commit()  # 再利用検知/ログアウトの失効は確実に残す（例外時も維持）
