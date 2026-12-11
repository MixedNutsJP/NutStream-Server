"""track_mapper の rel_path 変換（04 §4）: 透過・先頭スラッシュ除去・非正規化。"""

from __future__ import annotations

from datetime import UTC, datetime

from app.domain.models import Track
from app.mappers.track_mapper import to_track_out

_NOW = datetime(2026, 8, 1, tzinfo=UTC)


def _track(rel_path: str) -> Track:
    return Track(
        id=1, title="t", artist=None, album_id="a", album="al", album_artist="aa",
        series="s", rel_path=rel_path, disc_no=None, track_no=None, year=None,
        duration=1.0, codec="flac", sample_rate=44100, bit_depth=16, channels=2,
        bitrate=1000, has_art=False, updated_at=_NOW,
    )


def test_relative_path_passthrough() -> None:
    rel = "架空楽団12/夜と朝の間 [Best Singles] [Disc 2]/Test Song.flac"
    assert to_track_out(_track(rel)).rel_path == rel


def test_leading_slash_stripped() -> None:
    assert to_track_out(_track("/星屑ユニット7/曲.flac")).rel_path == "星屑ユニット7/曲.flac"


def test_not_normalized_keeps_special_chars() -> None:
    # μ's / ☆ / ≡ を NFKC で潰さない。
    rel = "架空シリーズ/Ω's/☆≡/ときめき.flac"
    assert to_track_out(_track(rel)).rel_path == rel
