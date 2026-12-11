"""ジャケット ルータ（契約 §5 /cover/{album_id}）。

応答は `image/jpeg`。`album_id` が内容依存なので `immutable` + `ETag` を付ける。
画像を持たないアルバムは 404（クライアントは代替表示に切り替える）。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import FileResponse

from app.api.deps import get_cover_service, require_music_read
from app.application.cover_service import CoverService
from app.domain.models import AccessClaims, CoverSize

router = APIRouter(tags=["cover"])

_IMMUTABLE = "public, max-age=31536000, immutable"


@router.get("/cover/{album_id}")
def get_cover(
    album_id: str,
    request: Request,
    size: CoverSize = Query(default=CoverSize.LARGE),
    _principal: AccessClaims = Depends(require_music_read),
    service: CoverService = Depends(get_cover_service),
) -> Response:
    path = service.fetch(album_id, size)  # 無ければ NotFoundError → 404
    etag = f'"{album_id}-{size.value}"'  # 内容依存で安定
    headers = {"Cache-Control": _IMMUTABLE, "ETag": etag}
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return FileResponse(path, media_type="image/jpeg", headers=headers)
