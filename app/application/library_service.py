"""ライブラリ ユースケース（sync/tracks/artists/albums/search）。

`/sync` はトラックを単一の真実として提供する（04 §4）。集約は TrackRepository に委譲。
"""

from __future__ import annotations

from datetime import UTC, datetime

from app.application.results import AlbumDetail, SyncResult
from app.domain.errors import NotFoundError
from app.domain.models import Album, Artist, SearchHits, Track
from app.domain.normalization import normalize_search_text
from app.domain.ports import TombstoneRepository, TrackRepository


def _now_utc() -> datetime:
    return datetime.now(UTC)


def _max_ignoring_none(a: datetime | None, b: datetime | None) -> datetime | None:
    """None を無視して大きい方を返す（両方 None なら None）。"""
    if a is None:
        return b
    if b is None:
        return a
    return max(a, b)


class LibraryService:
    def __init__(self, tracks: TrackRepository, tombstones: TombstoneRepository) -> None:
        self._tracks = tracks
        self._tombstones = tombstones

    def sync(self, since: datetime | None, limit: int) -> SyncResult:
        rows = self._tracks.changed_since(since, limit + 1)  # (updated_at, id) 昇順
        has_more = len(rows) > limit
        page = rows[:limit]
        next_since = page[-1].updated_at if has_more and page else None
        deleted = self._tombstones.deleted_since(since)
        # server_time は updated_at と deleted_at の両時間軸の最大（巻き戻り防止）。
        server_time = (
            _max_ignoring_none(self._tracks.max_updated_at(), self._tombstones.max_deleted_at())
            or _now_utc()
        )
        return SyncResult(
            server_time=server_time,
            has_more=has_more,
            next_since=next_since,
            deleted_ids=tuple(deleted),
            tracks=tuple(page),
        )

    def track(self, track_id: int) -> Track:
        track = self._tracks.get(track_id)
        if track is None:
            raise NotFoundError(f"track {track_id} は存在しません")
        return track

    def artists(self) -> tuple[Artist, ...]:
        return self._tracks.list_artists()

    def albums(
        self, album_artist: str | None, series: str | None, offset: int, limit: int
    ) -> tuple[Album, ...]:
        return self._tracks.list_albums(album_artist, series, offset, limit)

    def album(self, album_id: str) -> AlbumDetail:
        album = self._tracks.get_album(album_id)
        if album is None:
            raise NotFoundError(f"album {album_id} は存在しません")
        return AlbumDetail(album=album, tracks=self._tracks.album_tracks(album_id))

    def search(self, q: str, limit: int) -> SearchHits:
        return self._tracks.search(normalize_search_text(q), limit)
