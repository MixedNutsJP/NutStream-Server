"""album_artist の末尾ロスター括弧除去の単体テスト（名前はすべて架空）。"""

from __future__ import annotations

from app.domain.album_artist import canonical_album_artist as c


def test_strips_trailing_roster() -> None:
    assert c("ほしぞら合唱部 (山田花子, 鈴木一郎, 佐藤三郎)") == "ほしぞら合唱部"
    assert c("LUMINA (Ann Lee, Ben Ito, Cara Mori)") == "LUMINA"
    assert c("Pop!Star! (青木あお, 赤井あか, 黄瀬きい)") == "Pop!Star!"


def test_strips_single_va_paren() -> None:
    # 1人ぶんの声優括弧（全角/半角・CV 表記）も単一末尾括弧なので剥がす。
    assert c("月島ゆめ(山田花子)") == "月島ゆめ"
    assert c("日向そら (CV.鈴木一郎)") == "日向そら"


def test_passes_through_multi_paren_strings() -> None:
    # 括弧が複数並ぶ複雑文字列は素通し（中途半端に末尾1組だけ剥がさない）。
    multi = "架空ユニット 月島ゆめ(CV：山田花子)、 日向そら(CV：鈴木一郎)、 星野みな(CV：佐藤三郎)"
    assert c(multi) == multi
    duo = "月島ゆめ (山田花子) & 日向そら (鈴木一郎)"
    assert c(duo) == duo


def test_keeps_clean_names() -> None:
    assert c("Ω's") == "Ω's"
    assert c("星屑ユニット7") == "星屑ユニット7"


def test_keeps_genuine_collaboration_without_parens() -> None:
    # 括弧なしの共作は正当な連名として維持する
    assert c("Taro Composer, Jiro Arranger") == "Taro Composer, Jiro Arranger"


def test_empty_after_strip_falls_back_to_original() -> None:
    assert c("(不明)") == "(不明)"
