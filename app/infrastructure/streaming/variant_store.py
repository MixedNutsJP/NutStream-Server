"""音質 variant の有無をファイル存在で解決する（配信時）。

variant は `{root}/{quality}/<原本 rel_path→.mp3>` に事前生成される（CLI transcode）。
存在すれば X-Accel の相対パス（`{quality}/…mp3`）を返し、無ければ None（呼び出し側が原音にフォールバック）。
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath

from app.domain.models import Quality
from app.domain.ports import VariantStore


class FsVariantStore(VariantStore):
    def __init__(self, root: Path) -> None:
        self._root = root

    def resolved_rel(self, rel_path: str, quality: Quality) -> str | None:
        if quality is Quality.ORIGIN:
            return None
        variant_rel = f"{quality.value}/{PurePosixPath(rel_path).with_suffix('.mp3').as_posix()}"
        return variant_rel if (self._root / variant_rel).is_file() else None
