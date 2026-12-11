"""MUSIC_ROOT を走査し `*.flac`/`*.mp3` を列挙する。

`(rel_path, size, mtime)` を付与し、差分判定（再解析回避）の材料にする。
`rel_path` は MUSIC_ROOT からの相対パスで区切りは "/"（POSIX）に固定する。
"""

from __future__ import annotations

from pathlib import Path

from app.domain.models import ScannedFile
from app.domain.ports import FileWalker

AUDIO_SUFFIXES: frozenset[str] = frozenset({".flac", ".mp3"})


class FsFileWalker(FileWalker):
    def walk(self, root: Path) -> tuple[ScannedFile, ...]:
        found: list[ScannedFile] = []
        for path in sorted(root.rglob("*")):
            if path.suffix.lower() not in AUDIO_SUFFIXES:
                continue
            if not path.is_file():
                continue
            stat = path.stat()
            found.append(
                ScannedFile(
                    rel_path=path.relative_to(root).as_posix(),
                    size=stat.st_size,
                    mtime=stat.st_mtime,
                )
            )
        return tuple(found)
