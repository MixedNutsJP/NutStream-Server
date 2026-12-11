"""ポート（`Protocol`）。ドメインが依存する外部能力の抽象。

実装は infrastructure 層に置き、コンストラクタ注入する。ドメインは
この抽象にのみ依存し、SQLAlchemy 等の具体技術を知らない。
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Protocol
from uuid import UUID

from app.domain.models import (
    AccessClaims,
    Account,
    Album,
    Artist,
    CoverSize,
    IssuedAccess,
    Quality,
    RawTags,
    RefreshTokenRecord,
    RotatedTokens,
    ScannedFile,
    SearchHits,
    Track,
)


class AccountRepository(Protocol):
    """アカウント読み取り（accounts）。AuthService が使用（書き込みしない）。"""

    def find_by_username(self, username: str) -> Account | None: ...
    def find_by_id(self, account_id: int) -> Account | None: ...  # refresh の claims 再構成用


class AccountAdminRepository(AccountRepository, Protocol):
    """アカウント管理（作成/停止/一覧/パスワード変更）。CLI と管理コンソールが使用。"""

    def create(
        self, username: str, password_hash: str,
        display_name: str | None, permissions: tuple[str, ...],
    ) -> Account: ...
    def set_disabled(self, username: str, disabled: bool) -> Account | None: ...
    def set_password(self, username: str, password_hash: str) -> Account | None: ...
    def delete(self, username: str) -> bool: ...  # 行削除。存在すれば True（停止とは別機能）
    def list_all(self) -> tuple[Account, ...]: ...


class PasswordVerifier(Protocol):
    """パスワード照合（Werkzeug scrypt）。AuthService が使用。"""

    def verify(self, stored: str, presented: str) -> bool: ...


class PasswordHasher(Protocol):
    """パスワード ハッシュ生成（Werkzeug scrypt）。CLI のアカウント作成が使用。"""

    def hash(self, password: str) -> str: ...


class TrackRepository(Protocol):
    """トラックと、その集約（artists/albums）を返す。"""

    def changed_since(self, since: datetime | None, limit: int) -> tuple[Track, ...]: ...
    def max_updated_at(self) -> datetime | None: ...
    def get(self, track_id: int) -> Track | None: ...
    def rel_path(self, track_id: int) -> str | None: ...
    def list_albums(
        self, album_artist: str | None, series: str | None, offset: int, limit: int
    ) -> tuple[Album, ...]: ...
    def get_album(self, album_id: str) -> Album | None: ...
    def album_tracks(self, album_id: str) -> tuple[Track, ...]: ...
    def list_artists(self) -> tuple[Artist, ...]: ...
    def search(self, q_norm: str, limit: int) -> SearchHits: ...


class TombstoneRepository(Protocol):
    """削除同期（track_tombstones）。"""

    def deleted_since(self, since: datetime | None) -> tuple[int, ...]: ...
    def max_deleted_at(self) -> datetime | None: ...  # server_time 巻き戻り防止


class RefreshTokenService(Protocol):
    """不透明リフレッシュ トークン（DB ハッシュ保存・ローテーション・再利用検知）。"""

    def issue(self, user_id: int, device_name: str | None) -> str: ...
    def rotate(self, presented: str) -> RotatedTokens: ...  # 再利用検知含む
    def revoke_family_of(self, presented: str) -> None: ...  # logout（冪等）


class RefreshTokenRepository(Protocol):
    """refresh_tokens の永続化。ローテーション ロジックは RefreshTokenService 側。"""

    def add(
        self,
        token_hash: str,
        user_id: int,
        family_id: UUID,
        device_name: str | None,
        expires_at: datetime,
    ) -> int: ...
    def find_by_hash(self, token_hash: str) -> RefreshTokenRecord | None: ...
    def mark_used(self, token_id: int, replaced_by: int) -> None: ...
    def revoke_family(self, family_id: UUID) -> None: ...


class AccessTokenCodec(Protocol):
    """ステートレス アクセストークン JWT（HS256）。claims に username/display_name も内包。"""

    def issue(
        self, user_id: int, username: str, display_name: str, permissions: tuple[str, ...]
    ) -> IssuedAccess: ...
    def decode(self, token: str) -> AccessClaims: ...  # 失敗時 AuthError


class LoginRateLimiter(Protocol):
    """ログイン失敗のレート制限。"""

    def check(self, username: str, ip: str) -> None: ...  # 超過で RateLimitedError
    def record(self, username: str, ip: str, success: bool) -> None: ...


class TagReader(Protocol):
    """mutagen によるタグ + 音声情報 + 埋め込み画像の読み取り。"""

    def read(self, path: Path) -> RawTags: ...


class FileWalker(Protocol):
    """MUSIC_ROOT を走査し `*.flac`/`*.mp3` を列挙する。"""

    def walk(self, root: Path) -> tuple[ScannedFile, ...]: ...


class CoverExtractor(Protocol):
    """埋め込み PICTURE を original/128/512 でキャッシュする（04 §5）。"""

    def extract(self, album_id: str, picture: bytes) -> bool: ...
    def cached_path(self, album_id: str, size: CoverSize) -> Path | None: ...


class VariantStore(Protocol):
    """配信時に音質 variant の有無を解決する。存在すれば X-Accel 相対パスを返す。"""

    def resolved_rel(self, rel_path: str, quality: Quality) -> str | None: ...


class VariantTranscoder(Protocol):
    """音質 variant(mp3) を事前生成する（CLI）。CoverExtractor と同形（冪等スキップ）。"""

    def cached_path(self, rel_path: str, quality: Quality) -> Path | None: ...
    def transcode(self, rel_path: str, quality: Quality) -> bool: ...


