"""ストリーミング ルータ（契約 §6 /stream/{track_id}）。

**空ボディ 200 に `X-Accel-Redirect` を返し、実バイト送出は nginx に委譲する**。
Python はバイト列に触れない。Range/206 は nginx のカーネル sendfile が担う。
`no-store`・Referer・UA・独自ヘッダ・N秒ルールを付けない（ExoPlayer を弾かない）。
トークンはクエリに載せず `Authorization` ヘッダで受ける（契約 §2.7）。
"""

from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Response

from app import events
from app.api.deps import get_stream_service, require_music_read
from app.application.stream_service import StreamService
from app.domain.models import AccessClaims, Quality

router = APIRouter(tags=["stream"])

# Media3 の CacheDataSource / オフライン DL を壊さないため no-store は付けない。
_CACHE_CONTROL = "private, max-age=0"


@router.get("/stream/{track_id}")
def stream(
    track_id: int,
    quality: Quality = Query(default=Quality.ORIGIN),  # 不正値は FastAPI 検証で 400
    principal: AccessClaims = Depends(require_music_read),
    service: StreamService = Depends(get_stream_service),
) -> Response:
    target = service.build(track_id, quality)  # 無ければ NotFoundError → 404
    # 再生イベント。曲名は DB のタグ（ファイル名がハッシュでも人間可読）。
    events.play(principal.username, track_id, target.title, target.codec, quality.value)
    accel = target.accel_location + quote(target.rel_path, safe="/")
    return Response(
        status_code=200,
        media_type=target.content_type,
        headers={
            "X-Accel-Redirect": accel,
            "Cache-Control": _CACHE_CONTROL,
        },
    )
