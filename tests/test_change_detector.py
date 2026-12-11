"""差分検知 ChangeDetector の単体テスト（契約 rel_path+file_size+mtime）。

#4 回帰: サイズを変えずタグだけ書き換え、mtime だけが変わったファイルが「変更」と検知されること。
（この経路が抜けると、タグ修正が再スキャンで永遠に反映されない。）
"""

from __future__ import annotations

from app.domain.change_detection import ChangeDetector, FileState

_d = ChangeDetector()


def test_new_file_is_changed() -> None:
    assert _d.is_changed(None, size=100, mtime=1.0) is True


def test_identical_size_and_mtime_is_unchanged() -> None:
    prior = FileState(size=100, mtime=1000.0)
    assert _d.is_changed(prior, size=100, mtime=1000.0) is False


def test_size_change_is_detected() -> None:
    prior = FileState(size=100, mtime=1000.0)
    assert _d.is_changed(prior, size=101, mtime=1000.0) is True


def test_tag_only_edit_same_size_new_mtime_is_detected() -> None:
    # #4: 音声もサイズも不変、mtime だけ更新（FLAC のパディング内タグ編集）。必ず検知する。
    prior = FileState(size=78_397_408, mtime=1_773_230_333.0)
    assert _d.is_changed(prior, size=78_397_408, mtime=1_785_567_615.46) is True


def test_mtime_going_backward_is_detected() -> None:
    # 古い mtime を持つファイルへ差し替えられた場合も「変更」（== 比較なので前後どちらでも検知）。
    prior = FileState(size=100, mtime=2000.0)
    assert _d.is_changed(prior, size=100, mtime=1000.0) is True
