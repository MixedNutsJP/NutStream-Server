"""差分スキャンの全体調停（走査→差分判定→タグ読取→upsert→トゥームストーン）。

状態遷移の要点:
- `(rel_path, size, mtime)` 一致は再解析しない。
- `has_art = has_picture`（トラック粒度。カバーキャッシュ状態と独立）。
- 変更行の `updated_at` は実行ごとに単調増加（base=now + i µs）させ sync のタイブレークにする。
- カバー画像の生成（Pillow）はフェーズ5。ここでは has_art フラグのみ立てる。
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import delete, distinct, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.domain.album_artist import canonical_album_artist
from app.domain.change_detection import ChangeDetector, FileState
from app.domain.ids import album_id_of
from app.domain.models import CoverSize, RawTags, ScannedFile, ScanReport
from app.domain.normalization import normalize_search_text
from app.domain.ports import CoverExtractor, FileWalker, TagReader
from app.infrastructure.db.models import TrackRow, TrackTombstoneRow

_log = logging.getLogger("nutstream.scanner")


class LibraryScanner:
    def __init__(
        self,
        session: Session,
        walker: FileWalker,
        tags: TagReader,
        covers: CoverExtractor,
        music_root: Path,
    ) -> None:
        self._session = session
        self._walker = walker
        self._tags = tags
        self._covers = covers  # カバー抽出はフェーズ5で使用
        self._music_root = music_root
        self._detector = ChangeDetector()  # 差分判定（契約 rel_path+size+mtime）

    def scan(self) -> ScanReport:
        existing = self._load_existing()  # rel_path -> (id, FileState)
        walked = self._walker.walk(self._music_root)
        seen: set[str] = set()
        covered: set[str] = set()  # 本走査でカバー処理済みの album_id
        base = datetime.now(UTC)
        counter = 0
        inserted = updated = skipped = rewrites = 0

        for file in walked:
            seen.add(file.rel_path)
            entry = existing.get(file.rel_path)
            prior = entry[1] if entry is not None else None
            if not self._detector.is_changed(prior, file.size, file.mtime):
                skipped += 1
                continue
            raw = self._tags.read(self._music_root / file.rel_path)
            album_id, rewritten = self._upsert(
                file, raw, updated_at=base + timedelta(microseconds=counter)
            )
            counter += 1
            rewrites += int(rewritten)
            if prior is None:
                inserted += 1
            else:
                updated += 1
            self._maybe_extract_cover(album_id, raw, covered)

        deleted = self._tombstone_missing(existing, seen, deleted_at=base)
        self._session.commit()
        if rewrites:
            _log.info("album_artist を %d 件正規化した（詳細は上記 INFO ログ）", rewrites)

        artists, albums, roster = self._aggregate_counts()
        return ScanReport(
            scanned=len(walked),
            inserted=inserted,
            updated=updated,
            skipped=skipped,
            deleted=deleted,
            artists=artists,
            albums=albums,
            roster_album_artists=roster,
            album_artist_rewrites=rewrites,
        )

    # -- 内部 -----------------------------------------------------------------

    def _load_existing(self) -> dict[str, tuple[int, FileState]]:
        rows = self._session.execute(
            select(TrackRow.id, TrackRow.rel_path, TrackRow.file_size, TrackRow.mtime)
        ).all()
        return {rel_path: (id_, FileState(size, mtime)) for id_, rel_path, size, mtime in rows}

    def _upsert(self, file: ScannedFile, raw: RawTags, *, updated_at: datetime) -> tuple[str, bool]:
        path = Path(file.rel_path)
        parts = path.parts
        series = parts[0]
        folder_album = parts[1] if len(parts) >= 2 else parts[0]
        album = raw.album or folder_album
        # タグに title が無い場合はファイル名 stem で補完（契約 title 必須）。
        title = raw.title or path.stem
        # 声優ロスター括弧を除去して集約の正にする。
        source_album_artist = raw.album_artist or series
        album_artist = canonical_album_artist(source_album_artist)
        rewritten = album_artist != source_album_artist.strip()
        if rewritten:  # silently 書き換えず加工を可視化する
            _log.info(
                "album_artist 正規化: %r → %r [%s]", source_album_artist, album_artist, file.rel_path
            )
        album_id = album_id_of(album_artist, album)
        values: dict[str, object] = {
            "rel_path": file.rel_path,
            "file_size": file.size,
            "mtime": file.mtime,
            "title": title,
            "artist": raw.artist,
            "album_artist": album_artist,
            "album": album,
            "series": series,
            "album_id": album_id,
            "track_no": raw.track_no,
            "track_total": raw.track_total,
            "disc_no": raw.disc_no,
            "disc_total": raw.disc_total,
            "year": raw.year,
            "duration": raw.duration,
            "codec": raw.codec,
            "sample_rate": raw.sample_rate,
            "bit_depth": raw.bit_depth,
            "channels": raw.channels,
            "bitrate": raw.bitrate,
            "has_art": raw.has_picture,
            "title_norm": normalize_search_text(title),
            "album_norm": normalize_search_text(album),
            "artist_norm": normalize_search_text(raw.artist or ""),
            "album_artist_norm": normalize_search_text(album_artist),
            "scanned_at": updated_at,
            "updated_at": updated_at,
        }
        stmt = pg_insert(TrackRow).values(**values)
        update_cols = {k: stmt.excluded[k] for k in values if k != "rel_path"}
        stmt = stmt.on_conflict_do_update(index_elements=[TrackRow.rel_path], set_=update_cols)
        self._session.execute(stmt)
        return album_id, rewritten

    def _maybe_extract_cover(self, album_id: str, raw: RawTags, covered: set[str]) -> None:
        """album 単位で最初の1曲だけカバー抽出（has_art はトラック粒度で別途立つ）。"""
        if not raw.has_picture or raw.picture is None or album_id in covered:
            return
        covered.add(album_id)
        if self._covers.cached_path(album_id, CoverSize.ORIGINAL) is not None:
            return  # 既にキャッシュ済み（差分・再生成しない）
        self._covers.extract(album_id, raw.picture)

    def _tombstone_missing(
        self, existing: dict[str, tuple[int, FileState]], seen: set[str], *, deleted_at: datetime
    ) -> int:
        missing = [(rel, meta[0]) for rel, meta in existing.items() if rel not in seen]
        for rel_path, track_id in missing:
            tomb = pg_insert(TrackTombstoneRow).values(
                track_id=track_id, rel_path=rel_path, deleted_at=deleted_at
            )
            tomb = tomb.on_conflict_do_update(
                index_elements=[TrackTombstoneRow.track_id],
                set_={"rel_path": rel_path, "deleted_at": deleted_at},
            )
            self._session.execute(tomb)
            self._session.execute(delete(TrackRow).where(TrackRow.id == track_id))
        return len(missing)

    def _aggregate_counts(self) -> tuple[int, int, int]:
        """(artists, albums, roster_album_artists) を返す。

        roster は正規化後も**末尾に括弧グループ**が残る album_artist 数＝末尾ロスターの取りこぼし
        （0 が正常）。中間に括弧を持つ不規則な連名クレジットや括弧なしの共作は末尾ロスター
        ではないため対象にしない（正当な複数アーティスト クレジットとして保持）。
        """
        artists = self._session.scalar(select(func.count(distinct(TrackRow.album_artist)))) or 0
        albums = self._session.scalar(select(func.count(distinct(TrackRow.album_id)))) or 0
        roster = (
            self._session.scalar(
                select(func.count(distinct(TrackRow.album_artist))).where(
                    TrackRow.album_artist.op("~")(r"\([^()]*\)\s*$")
                )
            )
            or 0
        )
        return artists, albums, roster
