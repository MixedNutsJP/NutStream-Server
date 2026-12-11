"""SQLAlchemy ORM モデル（`public` スキーマ）。

認証・認可は `accounts` で完結する。
"""

from __future__ import annotations

import datetime
import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    Identity,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, DOUBLE_PRECISION, REAL, TIMESTAMP, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.db.base import Base

_TZ_NOW = text("now()")


class TrackRow(Base):
    """tracks — トラック＝単一の真実。"""

    __tablename__ = "tracks"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    rel_path: Mapped[str] = mapped_column(Text, nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    mtime: Mapped[float] = mapped_column(DOUBLE_PRECISION, nullable=False)
    audio_md5: Mapped[str | None] = mapped_column(Text)

    title: Mapped[str] = mapped_column(Text, nullable=False)
    artist: Mapped[str | None] = mapped_column(Text)
    album_artist: Mapped[str] = mapped_column(Text, nullable=False)
    album: Mapped[str] = mapped_column(Text, nullable=False)
    series: Mapped[str] = mapped_column(Text, nullable=False)
    album_id: Mapped[str] = mapped_column(Text, nullable=False)
    track_no: Mapped[int | None] = mapped_column(Integer)
    track_total: Mapped[int | None] = mapped_column(Integer)
    disc_no: Mapped[int | None] = mapped_column(Integer)
    disc_total: Mapped[int | None] = mapped_column(Integer)
    year: Mapped[int | None] = mapped_column(Integer)

    duration: Mapped[float] = mapped_column(REAL, nullable=False)
    codec: Mapped[str] = mapped_column(Text, nullable=False)
    sample_rate: Mapped[int] = mapped_column(Integer, nullable=False)
    bit_depth: Mapped[int | None] = mapped_column(Integer)
    channels: Mapped[int] = mapped_column(Integer, nullable=False)
    bitrate: Mapped[int | None] = mapped_column(Integer)
    has_art: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))

    title_norm: Mapped[str] = mapped_column(Text, nullable=False)
    album_norm: Mapped[str] = mapped_column(Text, nullable=False)
    artist_norm: Mapped[str] = mapped_column(Text, nullable=False)
    album_artist_norm: Mapped[str] = mapped_column(Text, nullable=False)

    scanned_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=_TZ_NOW
    )
    updated_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False
    )

    __table_args__ = (
        UniqueConstraint("rel_path", name="uq_tracks_rel_path"),
        Index("ix_tracks_aggr", "album_artist", "album", "disc_no", "track_no"),
        Index("ix_tracks_series", "series"),
        Index("ix_tracks_updated", "updated_at", "id"),
        Index("ix_tracks_album", "album_id"),
        Index("ix_tracks_tnorm", "title_norm"),
        Index("ix_tracks_anorm", "artist_norm"),
        Index("ix_tracks_alnorm", "album_norm"),
        Index("ix_tracks_aanorm", "album_artist_norm"),
    )


class AccountRow(Base):
    """accounts — アカウント（認証＋認可）。"""

    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    username: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    display_name: Mapped[str | None] = mapped_column(Text)
    permissions: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, server_default=text("'{music.read}'")
    )
    disabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    created_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=_TZ_NOW
    )

    __table_args__ = (UniqueConstraint("username", name="uq_accounts_username"),)


class RefreshTokenRow(Base):
    """refresh_tokens — ローテーション・再利用検知。"""

    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    family_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    token_hash: Mapped[str] = mapped_column(Text, nullable=False)
    device_name: Mapped[str | None] = mapped_column(Text)
    issued_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=_TZ_NOW
    )
    expires_at: Mapped[datetime.datetime] = mapped_column(TIMESTAMP(timezone=True), nullable=False)
    used_at: Mapped[datetime.datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    replaced_by: Mapped[int | None] = mapped_column(BigInteger)
    revoked: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))

    __table_args__ = (
        UniqueConstraint("token_hash", name="uq_refresh_tokens_token_hash"),
        Index("ix_refresh_family", "family_id"),
        Index("ix_refresh_user", "user_id"),
    )


class LoginAttemptRow(Base):
    """login_attempts — レート制限。"""

    __tablename__ = "login_attempts"

    id: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    username: Mapped[str] = mapped_column(Text, nullable=False)
    ip_address: Mapped[str] = mapped_column(Text, nullable=False)
    success: Mapped[bool] = mapped_column(Boolean, nullable=False)
    attempted_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=_TZ_NOW
    )

    __table_args__ = (
        Index("ix_login_attempts_lookup", "username", "ip_address", "attempted_at"),
    )


class TrackTombstoneRow(Base):
    """track_tombstones — 削除同期。"""

    __tablename__ = "track_tombstones"

    track_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    rel_path: Mapped[str] = mapped_column(Text, nullable=False)
    deleted_at: Mapped[datetime.datetime] = mapped_column(
        TIMESTAMP(timezone=True), nullable=False, server_default=_TZ_NOW
    )

    __table_args__ = (Index("ix_tombstones_deleted", "deleted_at"),)

