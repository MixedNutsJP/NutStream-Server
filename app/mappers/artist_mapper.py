"""Artist ドメイン → ArtistOut スキーマ変換。"""

from __future__ import annotations

from app.domain.models import Artist
from app.schemas.library import ArtistOut


def to_artist_out(artist: Artist) -> ArtistOut:
    return ArtistOut(
        album_artist=artist.album_artist,
        series=artist.series,
        album_count=artist.album_count,
        track_count=artist.track_count,
    )
