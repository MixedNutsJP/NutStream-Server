"""検索用 文字列正規化（契約 04 §7 の6手順・非 NFKC）。

クライアントの Kotlin 実装と**完全一致**させる。NFKC は使わない
（`μ's` の μ、`☆`、`≡`、`♰` が壊れるため）。`title/album/artist/album_artist`
の各 `*_norm` 列に同一関数を適用する。
"""

from __future__ import annotations

import unicodedata

_FULLWIDTH_TILDE = "～"  # ～ 全角チルダ（タグ内で既に優勢な形。統一先）
_WAVE_DASH = "〜"  # 〜 波ダッシュ
_ASCII_TILDE = "~"  # ~ 半角チルダ


def _build_width_map() -> dict[int, int]:
    """全角英数→半角 / 全角スペース→半角 / 全角ハイフン→半角（手順 2〜4）。"""
    width_map: dict[int, int] = {}
    for start, end in ((0xFF10, 0xFF19), (0xFF21, 0xFF3A), (0xFF41, 0xFF5A)):
        for code in range(start, end + 1):
            width_map[code] = code - 0xFEE0  # 全角→半角のオフセット
    width_map[0x3000] = 0x20  # 全角スペース → 半角スペース
    width_map[0xFF0D] = 0x2D  # 全角ハイフンマイナス → 半角
    return width_map


_WIDTH_MAP = _build_width_map()


def normalize_search_text(value: str) -> str:
    """契約6手順を順に適用する。

    1. Unicode NFC
    2. 全角英数 → 半角（U+FF10–19, U+FF21–3A, U+FF41–5A）
    3. 全角スペース U+3000 → 半角スペース
    4. 全角ハイフン U+FF0D → U+002D
    5. チルダ `~`(U+007E) / `〜`(U+301C) → `〜`(U+FF5E) に統一
    6. 小文字化
    """
    if not value:
        return value
    out = unicodedata.normalize("NFC", value)  # 1
    out = out.translate(_WIDTH_MAP)  # 2, 3, 4
    out = out.replace(_ASCII_TILDE, _FULLWIDTH_TILDE).replace(_WAVE_DASH, _FULLWIDTH_TILDE)  # 5
    return out.lower()  # 6
