"""LibraryService の単体テスト（sync ページング・server_time・検索正規化・NotFound）。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from app.application.library_service import LibraryService
from app.domain.errors import NotFoundError
from app.domain.models import Album, Artist, SearchHits, Track

_BASE = datetime(2026, 7, 31, 0, 0, 0, tzinfo=UTC)


def _track(track_id: int, updated_at: datetime) -> Track:
    return Track(
        id=track_id,
        title=f"t{track_id}",
        artist=None,
        album_id="a",
        album="album",
        album_artist="aa",
        series="s",
        rel_path=f"s/album/{track_id}.flac",
        disc_no=1,
        track_no=track_id,
        year=2026,
        duration=1.0,
        codec="flac",
        sample_rate=44100,
        bit_depth=16,
        channels=2,
        bitrate=1000,
        has_art=False,
        updated_at=updated_at,
    )


class FakeTrackRepo:
    def __init__(
        self,
        tracks: tuple[Track, ...] = (),
        max_updated: datetime | None = None,
        one: Track | None = None,
        album: Album | None = None,
    ) -> None:
        self._tracks = tracks
        self._max_updated = max_updated
        self._one = one
        self._album = album
        self.searched_norm: str | None = None

    def changed_since(self, since: datetime | None, limit: int) -> tuple[Track, ...]:
        return self._tracks[:limit]

    def max_updated_at(self) -> datetime | None:
        return self._max_updated

    def get(self, track_id: int) -> Track | None:
        return self._one

    def rel_path(self, track_id: int) -> str | None:
        return None

    def list_albums(
        self, album_artist: str | None, series: str | None, offset: int, limit: int
    ) -> tuple[Album, ...]:
        return (self._album,) if self._album else ()

    def get_album(self, album_id: str) -> Album | None:
        return self._album

    def album_tracks(self, album_id: str) -> tuple[Track, ...]:
        return self._tracks

    def list_artists(self) -> tuple[Artist, ...]:
        return (Artist(album_artist="aa", series="s", album_count=1, track_count=2),)

    def search(self, q_norm: str, limit: int) -> SearchHits:
        self.searched_norm = q_norm
        return SearchHits(artists=(), albums=(), tracks=())


class FakeTombstoneRepo:
    def __init__(
        self, deleted: tuple[int, ...] = (), max_deleted: datetime | None = None
    ) -> None:
        self._deleted = deleted
        self._max_deleted = max_deleted

    def deleted_since(self, since: datetime | None) -> tuple[int, ...]:
        return self._deleted

    def max_deleted_at(self) -> datetime | None:
        return self._max_deleted


def test_sync_paging_sets_has_more_and_next_since() -> None:
    t1, t2, t3 = _track(1, _BASE), _track(2, _BASE + timedelta(microseconds=1)), _track(
        3, _BASE + timedelta(microseconds=2)
    )
    tracks = FakeTrackRepo(tracks=(t1, t2, t3), max_updated=t3.updated_at)
    result = LibraryService(tracks, FakeTombstoneRepo()).sync(since=None, limit=2)
    assert result.has_more is True
    assert len(result.tracks) == 2  # limit+1 の3件目は落とす
    assert result.next_since == t2.updated_at  # ページ最終要素の updated_at


def test_sync_last_page_has_no_next_since() -> None:
    t1 = _track(1, _BASE)
    result = LibraryService(FakeTrackRepo((t1,), max_updated=_BASE), FakeTombstoneRepo()).sync(
        since=None, limit=10
    )
    assert result.has_more is False
    assert result.next_since is None


def test_server_time_uses_max_of_updated_and_deleted() -> None:
    later = _BASE + timedelta(hours=1)
    tracks = FakeTrackRepo(max_updated=_BASE)
    tombs = FakeTombstoneRepo(deleted=(9,), max_deleted=later)  # 削除の方が新しい
    result = LibraryService(tracks, tombs).sync(since=None, limit=10)
    assert result.server_time == later
    assert result.deleted_ids == (9,)


def test_track_not_found_raises() -> None:
    with pytest.raises(NotFoundError):
        LibraryService(FakeTrackRepo(one=None), FakeTombstoneRepo()).track(999)


def test_album_not_found_raises() -> None:
    with pytest.raises(NotFoundError):
        LibraryService(FakeTrackRepo(album=None), FakeTombstoneRepo()).album("deadbeef")


def test_search_delegates_normalized_query() -> None:
    tracks = FakeTrackRepo()
    LibraryService(tracks, FakeTombstoneRepo()).search("ＡＢＣ～", limit=50)
    assert tracks.searched_norm == "abc～"  # 6手順で正規化して委譲
