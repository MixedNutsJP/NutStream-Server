"""ドメイン例外 → 契約エラー形式（04 §3）への単一変換ハンドラ。"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.domain.errors import DomainError
from app.schemas.common import ErrorBody, ErrorResponse


def _error(status_code: int, code: str, message: str) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(code=code, message=message))
    return JSONResponse(status_code=status_code, content=body.model_dump())


async def _domain_error_handler(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, DomainError):  # 登録型と一致するため通常到達しない
        raise exc
    return _error(exc.http_status, exc.code, exc.message)


async def _validation_error_handler(request: Request, exc: Exception) -> JSONResponse:
    return _error(400, "bad_request", "リクエストが不正です")


async def _not_implemented_handler(request: Request, exc: Exception) -> JSONResponse:
    # フェーズ1骨格: 未実装エンドポイントは 501 を返す（後続フェーズで実装）。
    return _error(501, "not_implemented", "未実装です")


async def _unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    return _error(500, "server_error", "サーバ内部エラー")


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, _domain_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)
    app.add_exception_handler(NotImplementedError, _not_implemented_handler)
    app.add_exception_handler(Exception, _unhandled_error_handler)
