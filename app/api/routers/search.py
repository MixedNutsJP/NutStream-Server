"""検索ルータ（契約 §4 /search）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_library_service, require_music_read
from app.application.library_service import LibraryService
from app.domain.models import AccessClaims
from app.mappers.library_mapper import to_search_response
from app.schemas.library import SearchResponse

router = APIRouter(tags=["library"])


@router.get("/search", response_model=SearchResponse)
def search(
    q: str = Query(min_length=1),
    limit: int = Query(default=50, ge=1, le=200),
    _principal: AccessClaims = Depends(require_music_read),
    service: LibraryService = Depends(get_library_service),
) -> SearchResponse:
    return to_search_response(service.search(q, limit))
