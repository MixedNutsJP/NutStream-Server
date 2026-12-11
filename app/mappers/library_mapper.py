"""ライブラリ結果 → レスポンス スキーマ変換（sync / search）。"""

from __future__ import annotations

from app.application.results import SyncResult
from app.domain.models import SearchHits
from app.mappers.album_mapper import to_album_out
from app.mappers.artist_mapper import to_artist_out
from app.mappers.track_mapper import to_track_out
from app.schemas.library import SearchResponse, SyncResponse


def to_sync_response(result: SyncResult) -> SyncResponse:
    return SyncResponse(
        server_time=result.server_time,
        has_more=result.has_more,
        next_since=result.next_since,
        deleted_ids=list(result.deleted_ids),
        tracks=[to_track_out(t) for t in result.tracks],
    )


def to_search_response(hits: SearchHits) -> SearchResponse:
    return SearchResponse(
        artists=[to_artist_out(a) for a in hits.artists],
        albums=[to_album_out(a) for a in hits.albums],
        tracks=[to_track_out(t) for t in hits.tracks],
    )
