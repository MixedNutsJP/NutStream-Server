"""ジャケット取得（キャッシュ済みパスを返す）。

抽出はスキャン時（CoverExtractor）。ここではキャッシュ参照のみ。無ければ 404（04 §5）。
"""

from __future__ import annotations

from pathlib import Path

from app.domain.errors import NotFoundError
from app.domain.models import CoverSize
from app.domain.ports import CoverExtractor, TrackRepository


class CoverService:
    def __init__(self, tracks: TrackRepository, covers: CoverExtractor) -> None:
        self._tracks = tracks
        self._covers = covers

    def fetch(self, album_id: str, size: CoverSize) -> Path:
        path = self._covers.cached_path(album_id, size)
        if path is None:
            raise NotFoundError(f"cover {album_id} ({size}) は存在しません")
        return path
