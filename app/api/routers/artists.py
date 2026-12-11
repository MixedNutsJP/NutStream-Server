"""アーティスト ルータ（契約 §4 /artists）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_library_service, require_music_read
from app.application.library_service import LibraryService
from app.domain.models import AccessClaims
from app.mappers.artist_mapper import to_artist_out
from app.schemas.library import ArtistOut

router = APIRouter(tags=["library"])


@router.get("/artists", response_model=list[ArtistOut])
def list_artists(
    _principal: AccessClaims = Depends(require_music_read),
    service: LibraryService = Depends(get_library_service),
) -> list[ArtistOut]:
    return [to_artist_out(a) for a in service.artists()]
