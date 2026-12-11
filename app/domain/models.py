"""ドメインモデル（凍結 dataclass・FW/ORM 非依存）。

API 契約（04）とデータモデル（05）に対応する不変値オブジェクト。
標準ライブラリと `@dataclass` のみを用いる。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

# ---------------------------------------------------------------------------
# ライブラリ エンティティ
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Track:
    """トラック＝単一の真実（04 §4 tracks[]）。

    `updated_at` は sync ページング用の内部フィールドで API には出さない。
    """

    id: int
    title: str
    artist: str | None
    album_id: str
    album: str
    album_artist: str
    series: str
    rel_path: str            # 音源ルートからの相対パス（posix・非正規化）。TrackOut に出す（04 §4）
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
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class Artist:
    """`album_artist` で集約したアーティスト（04 §4 /artists）。"""

    album_artist: str
    series: str
    album_count: int
    track_count: int


@dataclass(frozen=True, slots=True)
class Album:
    """`album_id` で集約したアルバム（04 §4 /albums）。"""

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


@dataclass(frozen=True, slots=True)
class SearchHits:
    """検索結果（04 §4 /search）。"""

    artists: tuple[Artist, ...]
    albums: tuple[Album, ...]
    tracks: tuple[Track, ...]


# ---------------------------------------------------------------------------
# 認証・認可
# ---------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Account:
    """アカウント（accounts）。認証＋認可を統合。

    `display_name` は NULL 可（login/refresh 時に username へフォールバック）。
    """

    id: int
    username: str
    password_hash: str
    display_name: str | None
    permissions: tuple[str, ...]
    disabled: bool

    def has(self, permission: str) -> bool:
        return permission in self.permissions


@dataclass(frozen=True, slots=True)
class CurrentUser:
    """/me・login の user 応答の源。JWT claims から復元できる。"""

    id: int
    username: str
    display_name: str
    permissions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AccessClaims:
    """アクセストークン JWT の検証済みクレーム（ステートレス認可の根拠）。"""

    user_id: int
    username: str
    display_name: str
    permissions: tuple[str, ...]

    def to_current_user(self) -> CurrentUser:
        return CurrentUser(
            id=self.user_id,
            username=self.username,
            display_name=self.display_name,
            permissions=self.permissions,
        )


@dataclass(frozen=True, slots=True)
class IssuedAccess:
    """発行したアクセストークン（値と有効期間）。"""

    token: str
    expires_in: int


@dataclass(frozen=True, slots=True)
class RotatedTokens:
    """リフレッシュ ローテーションの結果（新リフレッシュと持ち主）。"""

    user_id: int
    refresh_token: str


@dataclass(frozen=True, slots=True)
class RefreshTokenRecord:
    """refresh_tokens の1行（ローテーション・再利用検知に必要な状態）。"""

    id: int
    user_id: int
    family_id: UUID
    device_name: str | None
    used_at: datetime | None
    revoked: bool
    expires_at: datetime


# ---------------------------------------------------------------------------
# スキャナ 値オブジェクト
# ---------------------------------------------------------------------------


class CoverSize(StrEnum):
    """ジャケットのサイズ（04 §5）。"""

    SMALL = "128"
    LARGE = "512"
    ORIGINAL = "original"


class Quality(StrEnum):
    """ストリーミング音質。値はクエリ/ファイルパスにそのまま使う。"""

    ORIGIN = "origin"   # 原音（FLAC/MP3 無変換・既定）
    MIDDLE = "middle"   # mp3 320kbps
    LOW = "low"         # mp3 256kbps


@dataclass(frozen=True, slots=True)
class ScannedFile:
    """走査で発見した1ファイル（差分判定キー付き）。"""

    rel_path: str
    size: int
    mtime: float


@dataclass(frozen=True, slots=True)
class RawTags:
    """mutagen で読み取ったタグ + 音声情報 + 埋め込み画像（境界の型付きモデル）。"""

    title: str
    artist: str | None
    album_artist: str
    album: str | None
    track_no: int | None
    track_total: int | None
    disc_no: int | None
    disc_total: int | None
    year: int | None
    duration: float
    codec: str
    sample_rate: int
    bit_depth: int | None
    channels: int
    bitrate: int | None
    picture: bytes | None

    @property
    def has_picture(self) -> bool:
        return self.picture is not None


@dataclass(frozen=True, slots=True)
class ScanReport:
    """スキャン結果サマリ（CLI 検証出力）。"""

    scanned: int
    inserted: int
    updated: int
    skipped: int
    deleted: int
    artists: int
    albums: int
    roster_album_artists: int  # 末尾に括弧が残る album_artist 数＝タグ側で要修正
    album_artist_rewrites: int  # 本走査で album_artist を加工した件数
