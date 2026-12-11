"""FastAPI アプリ生成・ミドルウェア・ルータ登録。"""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, FastAPI
from starlette.staticfiles import StaticFiles

from app import __version__
from app.api.errors import register_error_handlers
from app.api.routers import (
    admin,
    albums,
    artists,
    auth,
    cover,
    health,
    search,
    stream,
    sync,
    tracks,
)
from app.config import get_settings
from app.logging_setup import setup_logging

_WEB_DIR = Path(__file__).resolve().parent.parent / "web"
# 管理コンソール UI の静的アセット（app/web/admin）。追加依存なし。
_ADMIN_WEB_DIR = _WEB_DIR / "admin"

# 契約プレフィックス配下に載せる機能ルータ。
_FEATURE_ROUTERS: tuple[APIRouter, ...] = (
    auth.router,
    sync.router,
    tracks.router,
    artists.router,
    albums.router,
    search.router,
    cover.router,
    stream.router,
    admin.router,
)


# HS256 の署名鍵の最小長。空や短い鍵ではトークンを偽造されうるため起動させない。
_MIN_JWT_SECRET_LENGTH = 32


def create_app() -> FastAPI:
    settings = get_settings()
    if len(settings.jwt_secret.get_secret_value()) < _MIN_JWT_SECRET_LENGTH:
        raise RuntimeError(
            f"JWT_SECRET が未設定か短すぎます（{_MIN_JWT_SECRET_LENGTH} 文字以上）。"
            "例: openssl rand -hex 32 の出力を .env に設定してください"
        )
    setup_logging(settings.log_dir, settings.log_retention_days, settings.log_level)
    logging.getLogger("app").info("NutStream API %s 起動（log_dir=%s）", __version__, settings.log_dir)
    app = FastAPI(title="NutStream API", version=__version__)
    register_error_handlers(app)

    app.include_router(health.router)  # /health（プレフィックスなし・監視用）
    for router in _FEATURE_ROUTERS:
        app.include_router(router, prefix=settings.api_prefix)

    # 管理コンソール UI。到達は内部リスナーのみ（公開経路は nginx が /admin を 404）。
    app.mount("/admin", StaticFiles(directory=_ADMIN_WEB_DIR, html=True), name="admin")
    return app


app = create_app()
