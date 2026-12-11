"""FLAC 原本を mp3 variant へ事前生成する（ffmpeg）。

CoverExtractor と同形（`cached_path` 存在ガードで冪等）。variant は音声のみ（埋め込み画像は含めない）で、
タグは継承する。高サンプルレートは libmp3lame が自動リサンプルする（mp3 は 48kHz 上限）。
出力は `{cache_dir}/{quality}/<原本 rel_path→.mp3>` に tree をミラーして書く。
"""

from __future__ import annotations

import subprocess
from pathlib import Path, PurePosixPath

from app.domain.models import Quality
from app.domain.ports import VariantTranscoder


class FfmpegMp3Transcoder(VariantTranscoder):
    def __init__(self, music_root: Path, cache_dir: Path, bitrates: dict[Quality, int]) -> None:
        self._music_root = music_root
        self._cache_dir = cache_dir
        self._bitrates = bitrates

    def _dst(self, rel_path: str, quality: Quality) -> Path:
        rel_mp3 = PurePosixPath(rel_path).with_suffix(".mp3").as_posix()
        return self._cache_dir / quality.value / rel_mp3

    def cached_path(self, rel_path: str, quality: Quality) -> Path | None:
        dst = self._dst(rel_path, quality)
        return dst if dst.is_file() else None

    def transcode(self, rel_path: str, quality: Quality) -> bool:
        src = self._music_root / rel_path
        dst = self._dst(rel_path, quality)
        dst.parent.mkdir(parents=True, exist_ok=True)
        kbps = self._bitrates[quality]
        cmd = [
            "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(src),
            "-map", "0:a:0",            # 音声のみ（埋め込み画像を落とす）
            "-map_metadata", "0",       # タグ継承
            "-c:a", "libmp3lame", "-b:a", f"{kbps}k",
            "-id3v2_version", "3",
            str(dst),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if result.returncode != 0:
            dst.unlink(missing_ok=True)  # 中途半端な出力を残さない
            return False
        return True
