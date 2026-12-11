"""Track ドメイン → TrackOut スキーマ変換。"""

from __future__ import annotations

from app.domain.models import Track
from app.schemas.library import TrackOut


def _to_client_rel_path(rel_path: str) -> str:
    """クライアントへ返す相対パスに整える（04 §4）。

    DB は音源ルートからの相対 posix を保持するため通常は素通し。防御的に先頭 `/` のみ除去して
    絶対パス化を防ぐ。**正規化はしない**（`μ's`/`☆`/`≡` を NFKC で潰さない）。
    """
    return rel_path.lstrip("/")


def to_track_out(track: Track) -> TrackOut:
    """内部フィールド `updated_at` は API に出さない。"""
    return TrackOut(
        id=track.id,
        title=track.title,
        artist=track.artist,
        album_id=track.album_id,
        album=track.album,
        album_artist=track.album_artist,
        series=track.series,
        rel_path=_to_client_rel_path(track.rel_path),
        disc_no=track.disc_no,
        track_no=track.track_no,
        year=track.year,
        duration=track.duration,
        codec=track.codec,
        sample_rate=track.sample_rate,
        bit_depth=track.bit_depth,
        channels=track.channels,
        bitrate=track.bitrate,
        has_art=track.has_art,
    )
