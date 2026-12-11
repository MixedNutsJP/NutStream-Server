"""ライブラリ スキーマ（契約 §4）。フィールド名は契約と 1:1。"""

from __future__ import annotations

from datetime import datetime

from app.schemas.common import BaseSchema


class TrackOut(BaseSchema):
    """契約 §4 tracks[] 要素。`/tracks/{id}` も同一形式。"""

    id: int
    title: str
    artist: str | None
    album_id: str
    album: str
    album_artist: str
    series: str
    rel_path: str            # 音源ルートからの相対パス（posix・非正規化・先頭 / なし・04 §4）
    disc_no: int | None
    track_no: int | None
    year: int | None
    duration: float
    codec: str
    sample_rate: int
    bit_depth: int | None
    channels: int
    bitrate: int | None
    has_art: bool


class ArtistOut(BaseSchema):
    """契約 §4 /artists。"""

    album_artist: str
    series: str
    album_count: int
    track_count: int


class AlbumOut(BaseSchema):
    """契約 §4 /albums。"""

    id: str
    album: str
    album_artist: str
    series: str
    year: int | None
    track_count: int
    disc_total: int | None
    has_art: bool
    max_sample_rate: int
    max_bit_depth: int | None


class AlbumDetailOut(AlbumOut):
    """契約 §4 /albums/{album_id}: アルバム情報 + tracks[]。"""

    tracks: list[TrackOut]


class SyncResponse(BaseSchema):
    """契約 §4 /sync。`next_since`/`server_time` は updated_at 由来の時刻。"""

    server_time: datetime
    has_more: bool
    next_since: datetime | None
    deleted_ids: list[int]
    tracks: list[TrackOut]


class SearchResponse(BaseSchema):
    """契約 §4 /search。"""

    artists: list[ArtistOut]
    albums: list[AlbumOut]
    tracks: list[TrackOut]
