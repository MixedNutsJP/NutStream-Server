"""差分同期ルータ（契約 §4 /sync）。クライアントが主に使う。"""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_library_service, require_music_read
from app.application.library_service import LibraryService
from app.domain.models import AccessClaims
from app.mappers.library_mapper import to_sync_response
from app.schemas.library import SyncResponse

router = APIRouter(tags=["library"])


@router.get("/sync", response_model=SyncResponse)
def sync(
    since: datetime | None = Query(default=None),
    limit: int = Query(default=1000, ge=1, le=1000),
    _principal: AccessClaims = Depends(require_music_read),
    service: LibraryService = Depends(get_library_service),
) -> SyncResponse:
    return to_sync_response(service.sync(since, limit))
