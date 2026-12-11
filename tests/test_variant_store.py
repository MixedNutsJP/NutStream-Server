"""FsVariantStore の解決ロジック: 実ファイル存在で判定・tree ミラー・origin は None。"""

from __future__ import annotations

from pathlib import Path

from app.domain.models import Quality
from app.infrastructure.streaming.variant_store import FsVariantStore


def _touch(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")


def test_resolved_rel_returns_mirror_path_when_present(tmp_path: Path) -> None:
    store = FsVariantStore(tmp_path)
    rel = "Series/Album/01.flac"
    _touch(tmp_path / "middle" / "Series/Album/01.mp3")
    assert store.resolved_rel(rel, Quality.MIDDLE) == "middle/Series/Album/01.mp3"


def test_resolved_rel_none_when_absent(tmp_path: Path) -> None:
    store = FsVariantStore(tmp_path)
    assert store.resolved_rel("Series/Album/01.flac", Quality.LOW) is None


def test_resolved_rel_origin_is_none(tmp_path: Path) -> None:
    store = FsVariantStore(tmp_path)
    _touch(tmp_path / "middle" / "a/b.mp3")  # あっても origin は解決しない
    assert store.resolved_rel("a/b.flac", Quality.ORIGIN) is None


def test_resolved_rel_keeps_non_ascii_and_low_tier(tmp_path: Path) -> None:
    store = FsVariantStore(tmp_path)
    rel = "星屑ユニット7/白い朝/07.flac"
    _touch(tmp_path / "low" / "星屑ユニット7/白い朝/07.mp3")
    assert store.resolved_rel(rel, Quality.LOW) == "low/星屑ユニット7/白い朝/07.mp3"
