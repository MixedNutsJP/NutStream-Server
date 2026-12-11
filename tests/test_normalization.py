"""正規化6手順（非 NFKC）の単体テスト。

字形が紛らわしい文字（チルダ類・濁点合成）は明示的に構築し、バイト厳密に検証する。
"""

from __future__ import annotations

import unicodedata

from app.domain.normalization import normalize_search_text as n

_ASCII_TILDE = "~"  # ~
_WAVE_DASH = "〜"  # 〜
_FULLWIDTH_TILDE = "～"  # ～


def test_fullwidth_alnum_to_halfwidth_and_lower() -> None:
    assert n("ＡＢＣ１２３") == "abc123"


def test_fullwidth_space_to_halfwidth() -> None:
    assert n("ＡＢ　ＣＤ") == "ab cd"


def test_fullwidth_hyphen_to_halfwidth() -> None:
    # 全角ハイフンマイナス U+FF0D → 半角 U+002D
    assert n("X－Y") == "x-y"


def test_tilde_unified_to_fullwidth() -> None:
    # ~(U+007E) と 〜(U+301C) を ～(U+FF5E) に統一
    assert n(f"a{_ASCII_TILDE}b") == f"a{_FULLWIDTH_TILDE}b"
    assert n(f"a{_WAVE_DASH}b") == f"a{_FULLWIDTH_TILDE}b"


def test_non_nfkc_preserves_special_characters() -> None:
    # NFKC だと μ/☆/≡/♰ が別字に潰れる。非 NFKC なので保持される。
    assert n("μ's") == "μ's"
    assert n("☆≡♰") == "☆≡♰"


def test_nfc_composition() -> None:
    # 分解形（か + 濁点）が NFC で合成形になることを確認する
    composed = "が"
    decomposed = unicodedata.normalize("NFD", composed)
    assert len(decomposed) == 2  # 実際に分解されている前提
    assert n(decomposed) == composed


def test_empty_string() -> None:
    assert n("") == ""
