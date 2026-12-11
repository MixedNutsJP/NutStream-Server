"""Album ドメイン → AlbumOut / AlbumDetailOut スキーマ変換。"""

from __future__ import annotations

from app.application.results import AlbumDetail
from app.domain.models import Album
from app.mappers.track_mapper import to_track_out
from app.schemas.library import AlbumDetailOut, AlbumOut


def to_album_out(album: Album) -> AlbumOut:
    return AlbumOut(
        id=album.id,
        album=album.album,
        album_artist=album.album_artist,
        series=album.series,
        year=album.year,
        track_count=album.track_count,
        disc_total=album.disc_total,
        has_art=album.has_art,
        max_sample_rate=album.max_sample_rate,
        max_bit_depth=album.max_bit_depth,
    )


def to_album_detail_out(detail: AlbumDetail) -> AlbumDetailOut:
    album = detail.album
    return AlbumDetailOut(
        id=album.id,
        album=album.album,
        album_artist=album.album_artist,
        series=album.series,
        year=album.year,
        track_count=album.track_count,
        disc_total=album.disc_total,
        has_art=album.has_art,
        max_sample_rate=album.max_sample_rate,
        max_bit_depth=album.max_bit_depth,
        tracks=[to_track_out(t) for t in detail.tracks],
    )
