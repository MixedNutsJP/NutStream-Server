"""トラックと集約（artists/albums/search）の永続化（tracks）。

実テーブルは tracks のみ。artists/albums は GROUP BY で返す。
DB 行 → ドメインの変換は本モジュール内に閉じる（外部境界の型付け）。
検索は正規化列（*_norm、集約キーと同値）を ILIKE で絞る。
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Row, Select, distinct, func, select
from sqlalchemy.orm import Session

from app.domain.models import Album, Artist, SearchHits, Track
from app.domain.ports import TrackRepository
from app.infrastructure.db.models import TrackRow


def _to_track(row: TrackRow) -> Track:
    return Track(
        id=row.id,
        title=row.title,
        artist=row.artist,
        album_id=row.album_id,
        album=row.album,
        album_artist=row.album_artist,
        series=row.series,
        rel_path=row.rel_path,
        disc_no=row.disc_no,
        track_no=row.track_no,
        year=row.year,
        duration=row.duration,
        codec=row.codec,
        sample_rate=row.sample_rate,
        bit_depth=row.bit_depth,
        channels=row.channels,
        bitrate=row.bitrate,
        has_art=row.has_art,
        updated_at=row.updated_at,
    )


def _artists_select() -> Select[tuple[str, str, int, int]]:
    return select(
        TrackRow.album_artist.label("album_artist"),
        func.min(TrackRow.series).label("series"),
        func.count(distinct(TrackRow.album_id)).label("album_count"),
        func.count().label("track_count"),
    ).group_by(TrackRow.album_artist)


def _to_artist(row: Row[tuple[str, str, int, int]]) -> Artist:
    return Artist(
        album_artist=str(row.album_artist),
        series=str(row.series),
        album_count=int(row.album_count),
        track_count=int(row.track_count),
    )


def _albums_select() -> Select[tuple[object, ...]]:
    return select(
        TrackRow.album_id.label("id"),
        func.min(TrackRow.album).label("album"),
        TrackRow.album_artist.label("album_artist"),
        func.min(TrackRow.series).label("series"),
        func.min(TrackRow.year).label("year"),
        func.count().label("track_count"),
        func.max(TrackRow.disc_total).label("disc_total"),
        func.bool_or(TrackRow.has_art).label("has_art"),
        func.max(TrackRow.sample_rate).label("max_sample_rate"),
        func.max(TrackRow.bit_depth).label("max_bit_depth"),
    ).group_by(TrackRow.album_id, TrackRow.album_artist)


def _to_album(row: Row[tuple[object, ...]]) -> Album:
    return Album(
        id=str(row.id),
        album=str(row.album),
        album_artist=str(row.album_artist),
        series=str(row.series),
        year=None if row.year is None else int(row.year),
        track_count=int(row.track_count),
        disc_total=None if row.disc_total is None else int(row.disc_total),
        has_art=bool(row.has_art),
        max_sample_rate=int(row.max_sample_rate),
        max_bit_depth=None if row.max_bit_depth is None else int(row.max_bit_depth),
    )


class SqlTrackRepository(TrackRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def changed_since(self, since: datetime | None, limit: int) -> tuple[Track, ...]:
        stmt = (
            select(TrackRow).order_by(TrackRow.updated_at.asc(), TrackRow.id.asc()).limit(limit)
        )
        if since is not None:
            stmt = stmt.where(TrackRow.updated_at > since)
        return tuple(_to_track(r) for r in self._session.scalars(stmt))

    def max_updated_at(self) -> datetime | None:
        return self._session.scalar(select(func.max(TrackRow.updated_at)))

    def get(self, track_id: int) -> Track | None:
        row = self._session.get(TrackRow, track_id)
        return _to_track(row) if row is not None else None

    def rel_path(self, track_id: int) -> str | None:
        return self._session.scalar(select(TrackRow.rel_path).where(TrackRow.id == track_id))

    def list_albums(
        self, album_artist: str | None, series: str | None, offset: int, limit: int
    ) -> tuple[Album, ...]:
        stmt = _albums_select()
        if album_artist is not None:
            stmt = stmt.where(TrackRow.album_artist == album_artist)
        if series is not None:
            stmt = stmt.where(TrackRow.series == series)
        stmt = (
            stmt.order_by(TrackRow.album_artist, func.min(TrackRow.album))
            .offset(offset)
            .limit(limit)
        )
        return tuple(_to_album(r) for r in self._session.execute(stmt))

    def get_album(self, album_id: str) -> Album | None:
        row = self._session.execute(_albums_select().where(TrackRow.album_id == album_id)).first()
        return _to_album(row) if row is not None else None

    def album_tracks(self, album_id: str) -> tuple[Track, ...]:
        stmt = (
            select(TrackRow)
            .where(TrackRow.album_id == album_id)
            .order_by(TrackRow.disc_no, TrackRow.track_no)
        )
        return tuple(_to_track(r) for r in self._session.scalars(stmt))

    def list_artists(self) -> tuple[Artist, ...]:
        stmt = _artists_select().order_by(TrackRow.album_artist)
        return tuple(_to_artist(r) for r in self._session.execute(stmt))

    def search(self, q_norm: str, limit: int) -> SearchHits:
        pattern = f"%{q_norm}%"
        artist_stmt = (
            _artists_select()
            .where(TrackRow.album_artist_norm.ilike(pattern))
            .order_by(TrackRow.album_artist)
            .limit(limit)
        )
        album_stmt = (
            _albums_select()
            .where(TrackRow.album_norm.ilike(pattern))
            .order_by(TrackRow.album_artist, func.min(TrackRow.album))
            .limit(limit)
        )
        track_stmt = (
            select(TrackRow)
            .where(TrackRow.title_norm.ilike(pattern))
            .order_by(TrackRow.album_artist, TrackRow.album, TrackRow.disc_no, TrackRow.track_no)
            .limit(limit)
        )
        return SearchHits(
            artists=tuple(_to_artist(r) for r in self._session.execute(artist_stmt)),
            albums=tuple(_to_album(r) for r in self._session.execute(album_stmt)),
            tracks=tuple(_to_track(r) for r in self._session.scalars(track_stmt)),
        )
