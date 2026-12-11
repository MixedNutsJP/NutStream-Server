"""埋め込み PICTURE を original/128/512 でキャッシュする（Pillow・契約 §5）。

- `original`: 元が JPEG ならそのまま保存（無変換で最高品質）。それ以外は JPEG へ変換。
- `128`/`512`: Pillow で長辺基準に縮小し JPEG 保存。
キャッシュ ファイル名は `covers/{album_id}_{size}.jpg`（album_id が内容依存なので immutable 配信可）。
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from app.domain.models import CoverSize
from app.domain.ports import CoverExtractor

_JPEG_SOI = b"\xff\xd8"
_THUMB_PX: dict[CoverSize, int] = {CoverSize.SMALL: 128, CoverSize.LARGE: 512}


class PillowCoverExtractor(CoverExtractor):
    def __init__(self, cache_dir: Path) -> None:
        self._cache_dir = cache_dir

    def _path(self, album_id: str, size: CoverSize) -> Path:
        return self._cache_dir / f"{album_id}_{size.value}.jpg"

    def extract(self, album_id: str, picture: bytes) -> bool:
        try:
            image = Image.open(BytesIO(picture))
            image.load()
        except (UnidentifiedImageError, OSError):
            return False

        self._cache_dir.mkdir(parents=True, exist_ok=True)

        original = self._path(album_id, CoverSize.ORIGINAL)
        if picture[:2] == _JPEG_SOI:
            original.write_bytes(picture)  # 無変換で保存
        else:
            self._save_jpeg(image, original)

        for size, px in _THUMB_PX.items():
            thumb = image.copy()
            thumb.thumbnail((px, px))
            self._save_jpeg(thumb, self._path(album_id, size))
        return True

    def cached_path(self, album_id: str, size: CoverSize) -> Path | None:
        path = self._path(album_id, size)
        return path if path.is_file() else None

    @staticmethod
    def _save_jpeg(image: Image.Image, path: Path) -> None:
        image.convert("RGB").save(path, format="JPEG", quality=90)
