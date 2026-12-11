"""内容依存の安定 ID 生成。

`album_id = md5(album_artist + "\\x1f" + album).hexdigest()[:16]`。
入力は**正規化前の生**の `album_artist` と `album`（`album` は無ければ第2階層フォルダ名）。
連番にしないことで再スキャン後も ID が安定し、端末/ジャケット キャッシュが壊れない。
"""

from __future__ import annotations

import hashlib

_UNIT_SEPARATOR = "\x1f"  # 境界を明示し衝突を避ける（Unit Separator）
_ID_LENGTH = 16


def album_id_of(album_artist: str, album: str) -> str:
    """(album_artist, album) から安定した16桁の album_id を作る。"""
    key = f"{album_artist}{_UNIT_SEPARATOR}{album}"
    digest = hashlib.md5(key.encode("utf-8"), usedforsecurity=False).hexdigest()
    return digest[:_ID_LENGTH]
