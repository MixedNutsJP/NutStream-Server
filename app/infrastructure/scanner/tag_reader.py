"""mutagen によるタグ + 音声情報 + 埋め込み画像の読み取り。

境界の untyped な mutagen 戻り値をすべて型付きの `RawTags` に変換してから内側へ渡す。
参考 `scripts/reference/nas_lib.py` の tag 読取・`split_numeric` 相当を流用する。
"""

from __future__ import annotations

import re
from pathlib import Path

from mutagen.flac import FLAC
from mutagen.id3 import ID3
from mutagen.mp3 import MP3

from app.domain.models import RawTags
from app.domain.ports import TagReader

_YEAR_RE = re.compile(r"(\d{4})")


def _split_numeric(value: str | None) -> tuple[int | None, int | None]:
    """'11/15' -> (11, 15) / '04' -> (4, None) / '' -> (None, None)。"""
    if not value:
        return None, None
    head, _, tail = value.strip().partition("/")
    num = int(head) if head.strip().isdigit() else None
    total = int(tail) if tail.strip().isdigit() else None
    return num, total


def _parse_year(value: str | None) -> int | None:
    if not value:
        return None
    match = _YEAR_RE.search(value)
    return int(match.group(1)) if match else None


def _kbps_from_bytes(size_bytes: int, duration: float) -> int | None:
    if duration <= 0:
        return None
    return round(size_bytes * 8 / duration / 1000)


class MutagenTagReader(TagReader):
    def read(self, path: Path) -> RawTags:
        if path.suffix.lower() == ".flac":
            return self._read_flac(path)
        return self._read_mp3(path)

    def _read_flac(self, path: Path) -> RawTags:
        flac = FLAC(str(path))
        tags = flac.tags
        info = flac.info

        def first(key: str) -> str | None:
            if tags is None:
                return None
            values = tags.get(key)
            return str(values[0]) if values else None

        track_no, track_total = _split_numeric(first("tracknumber"))
        disc_no, disc_total = _split_numeric(first("discnumber"))
        # totaltracks/totaldiscs が別キーにある場合を補完。
        track_total = track_total or _split_numeric(first("totaltracks"))[0]
        disc_total = disc_total or _split_numeric(first("totaldiscs"))[0]

        pictures = list(flac.pictures)
        picture = self._pick_picture([(int(p.type), bytes(p.data)) for p in pictures])

        duration = float(info.length)
        return RawTags(
            title=first("title") or "",
            artist=first("artist"),
            album_artist=first("albumartist") or "",
            album=first("album"),
            track_no=track_no,
            track_total=track_total,
            disc_no=disc_no,
            disc_total=disc_total,
            year=_parse_year(first("date") or first("year")),
            duration=duration,
            codec="flac",
            sample_rate=int(info.sample_rate),
            bit_depth=int(info.bits_per_sample) or None,
            channels=int(info.channels),
            bitrate=_kbps_from_bytes(path.stat().st_size, duration),
            picture=picture,
        )

    def _read_mp3(self, path: Path) -> RawTags:
        mp3 = MP3(str(path))
        info = mp3.info
        id3 = mp3.tags if isinstance(mp3.tags, ID3) else None

        def text(frame_id: str) -> str | None:
            if id3 is None:
                return None
            frame = id3.get(frame_id)
            if frame is None or not getattr(frame, "text", None):
                return None
            return str(frame.text[0])

        track_no, track_total = _split_numeric(text("TRCK"))
        disc_no, disc_total = _split_numeric(text("TPOS"))

        picture: bytes | None = None
        if id3 is not None:
            apics = id3.getall("APIC")
            picture = self._pick_picture([(int(a.type), bytes(a.data)) for a in apics])

        duration = float(info.length)
        return RawTags(
            title=text("TIT2") or "",
            artist=text("TPE1"),
            album_artist=text("TPE2") or "",
            album=text("TALB"),
            track_no=track_no,
            track_total=track_total,
            disc_no=disc_no,
            disc_total=disc_total,
            year=_parse_year(text("TDRC") or text("TYER")),
            duration=duration,
            codec="mp3",
            sample_rate=int(info.sample_rate),
            bit_depth=None,  # MP3 に bit depth の概念はない
            channels=int(info.channels),
            bitrate=round(int(info.bitrate) / 1000) if info.bitrate else None,
            picture=picture,
        )

    @staticmethod
    def _pick_picture(pictures: list[tuple[int, bytes]]) -> bytes | None:
        """front cover(type=3) を優先し、無ければ先頭を返す。"""
        if not pictures:
            return None
        for pic_type, data in pictures:
            if pic_type == 3:  # front cover
                return data
        return pictures[0][1]
