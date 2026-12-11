"""TagReader の純粋ヘルパの単体テスト（数値分割・年抽出・ビットレート）。"""

from __future__ import annotations

from app.infrastructure.scanner.tag_reader import (
    _kbps_from_bytes,
    _parse_year,
    _split_numeric,
)


def test_split_numeric() -> None:
    assert _split_numeric("11/15") == (11, 15)
    assert _split_numeric("04") == (4, None)
    assert _split_numeric("7/") == (7, None)
    assert _split_numeric("") == (None, None)
    assert _split_numeric(None) == (None, None)
    assert _split_numeric("A/B") == (None, None)


def test_parse_year() -> None:
    assert _parse_year("2017") == 2017
    assert _parse_year("2017-05-01") == 2017
    assert _parse_year("") is None
    assert _parse_year(None) is None
    assert _parse_year("no-year") is None


def test_kbps_from_bytes() -> None:
    # 1,000,000 byte / 8秒 → 1,000,000*8/8/1000 = 1000 kbps
    assert _kbps_from_bytes(1_000_000, 8.0) == 1000
    assert _kbps_from_bytes(1_000_000, 0) is None
    assert _kbps_from_bytes(0, 10.0) == 0
