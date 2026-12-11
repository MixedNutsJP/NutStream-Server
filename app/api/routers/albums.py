"""アルバム ルータ（契約 §4 /albums, /albums/{album_id}）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_library_service, require_music_read
from app.application.library_service import LibraryService
from app.domain.models import AccessClaims
from app.mappers.album_mapper import to_album_detail_out, to_album_out
from app.schemas.library import AlbumDetailOut, AlbumOut

router = APIRouter(tags=["library"])


@router.get("/albums", response_model=list[AlbumOut])
def list_albums(
    album_artist: str | None = Query(default=None),
    series: str | None = Query(default=None),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=1000),
    _principal: AccessClaims = Depends(require_music_read),
    service: LibraryService = Depends(get_library_service),
) -> list[AlbumOut]:
    return [to_album_out(a) for a in service.albums(album_artist, series, offset, limit)]


@router.get("/albums/{album_id}", response_model=AlbumDetailOut)
def get_album(
    album_id: str,
    _principal: AccessClaims = Depends(require_music_read),
    service: LibraryService = Depends(get_library_service),
) -> AlbumDetailOut:
    return to_album_detail_out(service.album(album_id))
