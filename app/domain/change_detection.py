"""差分スキャンの変更検知（契約: `rel_path + file_size + mtime`）。

判定をスキャンループやルータに直書きせず、この純粋クラスに切り出す（テスト容易化）。
**タグのみ書き換え（音声不変・サイズ不変）でも `mtime` が変われば「変更」と判定する**
（FLAC のパディングブロック内でタグが収まりサイズが変わらないケースで重要）。

限界: 転送が mtime を保持し（`rsync -a` 等）かつサイズも不変だと `(size, mtime)` が一致し検知できない。
契約が `rel_path+file_size+mtime` のため仕様の範囲。確実な反映には転送で mtime を保持しない運用が要る。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FileState:
    """DB に保存済みの前回スキャン時点の状態（差分キー）。"""

    size: int
    mtime: float


class ChangeDetector:
    """`prior`（前回状態）と現在の `(size, mtime)` から再解析要否を判定する。"""

    def is_changed(self, prior: FileState | None, size: int, mtime: float) -> bool:
        if prior is None:
            return True  # 新規ファイル
        return prior.size != size or prior.mtime != mtime
