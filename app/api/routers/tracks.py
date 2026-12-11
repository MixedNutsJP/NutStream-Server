"""トラック ルータ（契約 §4 /tracks/{id}）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_library_service, require_music_read
from app.application.library_service import LibraryService
from app.domain.models import AccessClaims
from app.mappers.track_mapper import to_track_out
from app.schemas.library import TrackOut

router = APIRouter(tags=["library"])


@router.get("/tracks/{track_id}", response_model=TrackOut)
def get_track(
    track_id: int,
    _principal: AccessClaims = Depends(require_music_read),
    service: LibraryService = Depends(get_library_service),
) -> TrackOut:
    return to_track_out(service.track(track_id))
