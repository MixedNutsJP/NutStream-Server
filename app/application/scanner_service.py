"""差分スキャンの調停。

実処理（走査・タグ読取・差分判定・カバー抽出・upsert）はフェーズ2の LibraryScanner が担う。
ここではユースケース境界として scan を委譲する。
"""

from __future__ import annotations

from typing import Protocol

from app.domain.models import ScanReport


class Scanner(Protocol):
    """LibraryScanner の最小契約（infrastructure 実装をフェーズ2で注入）。"""

    def scan(self) -> ScanReport: ...


class ScannerService:
    def __init__(self, scanner: Scanner) -> None:
        self._scanner = scanner

    def rescan(self) -> ScanReport:
        return self._scanner.scan()
