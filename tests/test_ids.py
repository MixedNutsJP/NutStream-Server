"""album_id 生成の単体テスト。"""

from __future__ import annotations

import hashlib

from app.domain.ids import album_id_of


def test_length_and_hex() -> None:
    aid = album_id_of("星屑ユニット7", "白い朝の約束")
    assert len(aid) == 16
    assert all(c in "0123456789abcdef" for c in aid)


def test_stable_across_calls() -> None:
    a = album_id_of("μ's", "μ's BEST ALBUM")
    b = album_id_of("μ's", "μ's BEST ALBUM")
    assert a == b


def test_unit_separator_avoids_collision() -> None:
    # ("a","bc") と ("ab","c") は境界が違うので衝突しない
    assert album_id_of("a", "bc") != album_id_of("ab", "c")


def test_matches_reference_md5() -> None:
    key = "星屑ユニット7\x1f白い朝の約束"
    expected = hashlib.md5(key.encode("utf-8"), usedforsecurity=False).hexdigest()[:16]
    assert album_id_of("星屑ユニット7", "白い朝の約束") == expected
