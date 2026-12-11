"""PillowCoverExtractor の単体テスト（original/128/512 生成・cached_path・異常系）。"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from app.domain.models import CoverSize
from app.infrastructure.scanner.cover_extractor import PillowCoverExtractor
from PIL import Image


def _img_bytes(fmt: str, size: tuple[int, int] = (600, 400)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", size, (10, 20, 30)).save(buf, fmt)
    return buf.getvalue()


def test_extract_creates_three_sizes(tmp_path: Path) -> None:
    ext = PillowCoverExtractor(tmp_path / "covers")
    assert ext.extract("abc", _img_bytes("JPEG")) is True
    for size in CoverSize:
        path = ext.cached_path("abc", size)
        assert path is not None and path.is_file()


def test_thumbnails_fit_within_bounds(tmp_path: Path) -> None:
    ext = PillowCoverExtractor(tmp_path / "covers")
    ext.extract("abc", _img_bytes("JPEG", (1000, 800)))
    small = ext.cached_path("abc", CoverSize.SMALL)
    large = ext.cached_path("abc", CoverSize.LARGE)
    assert small is not None and large is not None
    assert max(Image.open(small).size) <= 128
    assert max(Image.open(large).size) <= 512


def test_original_jpeg_saved_verbatim(tmp_path: Path) -> None:
    ext = PillowCoverExtractor(tmp_path / "covers")
    data = _img_bytes("JPEG")
    ext.extract("j", data)
    original = ext.cached_path("j", CoverSize.ORIGINAL)
    assert original is not None
    assert original.read_bytes() == data  # 無変換で保存


def test_png_original_converted_to_jpeg(tmp_path: Path) -> None:
    ext = PillowCoverExtractor(tmp_path / "covers")
    ext.extract("p", _img_bytes("PNG"))
    original = ext.cached_path("p", CoverSize.ORIGINAL)
    assert original is not None
    assert Image.open(original).format == "JPEG"


def test_cached_path_none_when_absent(tmp_path: Path) -> None:
    ext = PillowCoverExtractor(tmp_path / "covers")
    assert ext.cached_path("missing", CoverSize.LARGE) is None


def test_bad_bytes_returns_false(tmp_path: Path) -> None:
    ext = PillowCoverExtractor(tmp_path / "covers")
    assert ext.extract("bad", b"not an image") is False
