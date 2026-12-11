"""ストリーミングのテスト: StreamService の音質分岐と /stream の X-Accel ヘッダ。

実バイト配信（Range/206）は nginx が担うためデプロイ時に通し確認する。ここではアプリが返す
X-Accel-Redirect（location 切替）・Content-Type・Cache-Control（no-store を付けない）を検証する。
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from pathlib import PurePosixPath

import pytest
from app.api.deps import get_stream_service
from app.application.results import StreamTarget
from app.application.stream_service import StreamService
from app.domain.errors import NotFoundError
from app.domain.models import Album, Artist, Quality, SearchHits, Track
from fastapi import FastAPI
from starlette.testclient import TestClient

_MUSIC = "/_music/"
_VARIANTS = "/_variants/"


class _FakeTracks:
    """TrackRepository（StreamService は get の rel_path/title のみ使用）。"""

    def __init__(self, rel: str | None) -> None:
        self._rel = rel

    def changed_since(self, since: datetime | None, limit: int) -> tuple[Track, ...]:
        return ()

    def max_updated_at(self) -> datetime | None:
        return None

    def get(self, track_id: int) -> Track | None:
        if self._rel is None:
            return None
        return Track(
            id=track_id,
            title="きらめきの歌",
            artist=None,
            album_id="a",
            album="album",
            album_artist="aa",
            series="s",
            rel_path=self._rel,
            disc_no=None,
            track_no=None,
            year=None,
            duration=1.0,
            codec="flac",
            sample_rate=44100,
            bit_depth=None,
            channels=2,
            bitrate=None,
            has_art=False,
            updated_at=datetime(2026, 1, 1),
        )

    def rel_path(self, track_id: int) -> str | None:
        return self._rel

    def list_albums(
        self, album_artist: str | None, series: str | None, offset: int, limit: int
    ) -> tuple[Album, ...]:
        return ()

    def get_album(self, album_id: str) -> Album | None:
        return None

    def album_tracks(self, album_id: str) -> tuple[Track, ...]:
        return ()

    def list_artists(self) -> tuple[Artist, ...]:
        return ()

    def search(self, q_norm: str, limit: int) -> SearchHits:
        return SearchHits(artists=(), albums=(), tracks=())


class _FakeVariants:
    """VariantStore。available に入っている (rel_path, quality) だけ variant が存在する。"""

    def __init__(self, available: set[tuple[str, Quality]] | None = None) -> None:
        self._available = available or set()

    def resolved_rel(self, rel_path: str, quality: Quality) -> str | None:
        if quality is Quality.ORIGIN or (rel_path, quality) not in self._available:
            return None
        return f"{quality.value}/{PurePosixPath(rel_path).with_suffix('.mp3').as_posix()}"


def _service(rel: str | None, available: set[tuple[str, Quality]] | None = None) -> StreamService:
    return StreamService(_FakeTracks(rel), _FakeVariants(available), _MUSIC, _VARIANTS)


def test_build_origin_flac() -> None:
    t = _service("Series/Album/01.flac").build(1, Quality.ORIGIN)
    assert t.accel_location == _MUSIC
    assert t.rel_path == "Series/Album/01.flac"
    assert t.content_type == "audio/flac"
    assert t.codec == "flac"
    assert t.title == "きらめきの歌"  # DB のタグ曲名（ファイル名 stem ではない）


def test_build_origin_mp3() -> None:
    t = _service("a/b.mp3").build(1, Quality.ORIGIN)
    assert t.accel_location == _MUSIC
    assert t.content_type == "audio/mpeg"


def test_build_middle_serves_variant_when_present() -> None:
    rel = "Series/Album/01.flac"
    t = _service(rel, {(rel, Quality.MIDDLE)}).build(1, Quality.MIDDLE)
    assert t.accel_location == _VARIANTS
    assert t.rel_path == "middle/Series/Album/01.mp3"
    assert t.content_type == "audio/mpeg"
    assert t.codec == "mp3"


def test_build_middle_falls_back_to_origin_when_absent() -> None:
    rel = "Series/Album/01.flac"
    t = _service(rel).build(1, Quality.MIDDLE)  # variant 未生成
    assert t.accel_location == _MUSIC
    assert t.rel_path == rel
    assert t.content_type == "audio/flac"


def test_build_low_for_mp3_source_falls_back_to_origin() -> None:
    t = _service("a/b.mp3").build(1, Quality.LOW)  # MP3 原本は variant を持たない
    assert t.accel_location == _MUSIC
    assert t.content_type == "audio/mpeg"


def test_build_unknown_extension() -> None:
    assert _service("a/b.wav").build(1, Quality.ORIGIN).content_type == "application/octet-stream"


def test_build_missing_raises_not_found() -> None:
    with pytest.raises(NotFoundError):
        _service(None).build(1, Quality.ORIGIN)


class _FakeStream:
    def __init__(self, target: StreamTarget | None = None, missing: bool = False) -> None:
        self._target = target
        self._missing = missing

    def build(self, track_id: int, quality: Quality) -> StreamTarget:
        if self._missing or self._target is None:
            raise NotFoundError(f"track {track_id} は存在しません")
        return self._target


def test_stream_origin_delegates_to_music_location(
    app: FastAPI, client: TestClient, make_token: Callable[..., str]
) -> None:
    target = StreamTarget(_MUSIC, "星屑ユニット7/白い朝/07.flac", "audio/flac", "flac", "曲名")
    app.dependency_overrides[get_stream_service] = lambda: _FakeStream(target)

    resp = client.get("/api/v1/stream/1", headers={"Authorization": f"Bearer {make_token()}"})

    assert resp.status_code == 200
    assert resp.content == b""  # Python はバイトに触れない（本体は空）
    accel = resp.headers["x-accel-redirect"]
    assert accel.startswith("/_music/")
    assert "%" in accel  # 非 ASCII の rel_path が percent-encode されている
    assert resp.headers["content-type"] == "audio/flac"
    assert resp.headers["cache-control"] == "private, max-age=0"
    assert "no-store" not in resp.headers["cache-control"]


def test_stream_middle_delegates_to_variants_location(
    app: FastAPI, client: TestClient, make_token: Callable[..., str]
) -> None:
    target = StreamTarget(_VARIANTS, "middle/星屑ユニット7/白い朝/07.mp3", "audio/mpeg", "mp3", "曲名")
    app.dependency_overrides[get_stream_service] = lambda: _FakeStream(target)

    resp = client.get(
        "/api/v1/stream/1?quality=middle", headers={"Authorization": f"Bearer {make_token()}"}
    )
    assert resp.status_code == 200
    assert resp.headers["x-accel-redirect"].startswith("/_variants/middle/")
    assert resp.headers["content-type"] == "audio/mpeg"


def test_stream_invalid_quality_is_400(
    app: FastAPI, client: TestClient, make_token: Callable[..., str]
) -> None:
    target = StreamTarget(_MUSIC, "a/b.flac", "audio/flac", "flac", "曲名")
    app.dependency_overrides[get_stream_service] = lambda: _FakeStream(target)
    resp = client.get(
        "/api/v1/stream/1?quality=bogus", headers={"Authorization": f"Bearer {make_token()}"}
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "bad_request"


def test_stream_missing_track_404(
    app: FastAPI, client: TestClient, make_token: Callable[..., str]
) -> None:
    app.dependency_overrides[get_stream_service] = lambda: _FakeStream(missing=True)
    resp = client.get("/api/v1/stream/999", headers={"Authorization": f"Bearer {make_token()}"})
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"


def test_stream_requires_auth(client: TestClient) -> None:
    assert client.get("/api/v1/stream/1").status_code == 401
