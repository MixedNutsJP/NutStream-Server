"""FfmpegMp3Transcoder のパス計算・スキップ判定。ffmpeg は起動しない。"""

from __future__ import annotations

from pathlib import Path

from app.domain.models import Quality
from app.infrastructure.scanner.mp3_transcoder import FfmpegMp3Transcoder

_BITRATES = {Quality.MIDDLE: 320, Quality.LOW: 256}


def _transcoder(tmp_path: Path) -> FfmpegMp3Transcoder:
    return FfmpegMp3Transcoder(tmp_path / "music", tmp_path / "variants", _BITRATES)


def test_dst_mirrors_tree_with_mp3_suffix(tmp_path: Path) -> None:
    t = _transcoder(tmp_path)
    dst = t._dst("Series/Album/01.flac", Quality.MIDDLE)
    assert dst == tmp_path / "variants" / "middle" / "Series/Album/01.mp3"


def test_cached_path_none_until_file_exists(tmp_path: Path) -> None:
    t = _transcoder(tmp_path)
    rel = "Series/Album/01.flac"
    assert t.cached_path(rel, Quality.LOW) is None
    dst = tmp_path / "variants" / "low" / "Series/Album/01.mp3"
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(b"x")
    assert t.cached_path(rel, Quality.LOW) == dst


def test_dst_keeps_non_ascii(tmp_path: Path) -> None:
    t = _transcoder(tmp_path)
    dst = t._dst("星屑ユニット7/白い朝/07.flac", Quality.LOW)
    assert dst == tmp_path / "variants" / "low" / "星屑ユニット7/白い朝/07.mp3"
