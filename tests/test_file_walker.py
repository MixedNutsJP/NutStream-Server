"""FsFileWalker の単体テスト（flac/mp3 のみ・相対パス POSIX・差分キー）。"""

from __future__ import annotations

from pathlib import Path

from app.infrastructure.scanner.file_walker import FsFileWalker


def test_walk_filters_and_reports(tmp_path: Path) -> None:
    (tmp_path / "SeriesA" / "AlbumX").mkdir(parents=True)
    flac = tmp_path / "SeriesA" / "AlbumX" / "01.flac"
    mp3 = tmp_path / "SeriesA" / "AlbumX" / "02.mp3"
    txt = tmp_path / "SeriesA" / "AlbumX" / "cover.txt"
    flac.write_bytes(b"x" * 10)
    mp3.write_bytes(b"y" * 20)
    txt.write_bytes(b"ignore")

    result = FsFileWalker().walk(tmp_path)

    rel_paths = [f.rel_path for f in result]
    assert rel_paths == ["SeriesA/AlbumX/01.flac", "SeriesA/AlbumX/02.mp3"]
    assert result[0].size == 10
    assert result[1].size == 20
    assert all(f.mtime > 0 for f in result)


def test_walk_empty(tmp_path: Path) -> None:
    assert FsFileWalker().walk(tmp_path) == ()
