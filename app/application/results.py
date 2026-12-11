"""アプリケーション層の結果 DTO（サービスの戻り値）。

ドメイン エンティティを束ねたユースケース出力。mappers が API スキーマへ変換する。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from app.domain.models import Album, CurrentUser, Track


@dataclass(frozen=True, slots=True)
class LoginResult:
    access_token: str
    refresh_token: str
    expires_in: int
    user: CurrentUser


@dataclass(frozen=True, slots=True)
class TokenResult:
    access_token: str
    refresh_token: str
    expires_in: int


@dataclass(frozen=True, slots=True)
class SyncResult:
    server_time: datetime
    has_more: bool
    next_since: datetime | None
    deleted_ids: tuple[int, ...]
    tracks: tuple[Track, ...]


@dataclass(frozen=True, slots=True)
class AlbumDetail:
    album: Album
    tracks: tuple[Track, ...]


@dataclass(frozen=True, slots=True)
class StreamTarget:
    """X-Accel 応答の組立に必要な情報。

    `accel_location` は nginx internal prefix（`/_music/` or `/_variants/`）、`rel_path` はその配下の相対。
    ルータが `accel_location + quote(rel_path)` を X-Accel-Redirect に組む。`codec`/`title` は再生イベント用
    （`title` は DB のタグ曲名。ハッシュ名ファイルでも人間可読にする）。
    """

    accel_location: str
    rel_path: str
    content_type: str
    codec: str
    title: str

