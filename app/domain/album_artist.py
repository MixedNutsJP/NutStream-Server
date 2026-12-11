"""album_artist の正規化（末尾の声優ロスター括弧を除去）。

同一ユニットが `X` と `X (メンバー, …)` に分裂している ALBUMARTIST タグの整備漏れを、
音声ファイルを書き換えずサーバ読取時に吸収する。対象は `album_artist` のみ
（`artist`＝曲ごとの実演者は生のまま保持）。

規則: **先頭（括弧より前）に括弧を含まず、末尾に括弧グループが1つだけ**のときに限り
その括弧を剥がす。括弧が複数ある／区切り(`、,&`)で名前が並ぶ複雑な文字列は**素通し**する
（中途半端に末尾1組だけ剥がして壊さない）。
"""

from __future__ import annotations

import re

# ^<括弧を含まない先頭>\s*(<入れ子なし括弧1組>)\s*$
# 全角/半角の括弧に対応。先頭 head に括弧が来る（＝括弧が複数）場合はマッチしない＝素通し。
_SINGLE_TRAILING_PARENS = re.compile(r"^(?P<head>[^()（）]*?)\s*[（(][^()（）]*[）)]\s*$")


def canonical_album_artist(value: str) -> str:
    """単一末尾括弧のロスターのみ剥がす。複雑文字列や剥がすと空になる場合は元の値を維持する。"""
    match = _SINGLE_TRAILING_PARENS.match(value)
    if match is None:
        return value.strip()
    head = match.group("head").strip()
    return head or value.strip()
