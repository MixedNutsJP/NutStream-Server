"""削除同期（track_tombstones）。"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.ports import TombstoneRepository
from app.infrastructure.db.models import TrackTombstoneRow


class SqlTombstoneRepository(TombstoneRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def deleted_since(self, since: datetime | None) -> tuple[int, ...]:
        stmt = select(TrackTombstoneRow.track_id).order_by(TrackTombstoneRow.track_id)
        if since is not None:
            stmt = stmt.where(TrackTombstoneRow.deleted_at > since)
        return tuple(self._session.scalars(stmt))

    def max_deleted_at(self) -> datetime | None:
        return self._session.scalar(select(func.max(TrackTombstoneRow.deleted_at)))
