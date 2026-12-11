"""ドメイン例外。`api/errors.py` の単一ハンドラが契約エラー形式（04 §3）へ変換する。

各例外は `http_status` と `code` を持ち、契約の対応表と一致させる。
"""

from __future__ import annotations


class DomainError(Exception):
    """全ドメイン例外の基底。`code`/`http_status`/`message` を保持する。"""

    http_status: int = 400
    default_code: str = "bad_request"

    def __init__(self, message: str, code: str | None = None) -> None:
        self.message = message
        self.code = code or self.default_code
        super().__init__(message)


class BadRequestError(DomainError):
    """400 bad_request。"""

    http_status = 400
    default_code = "bad_request"


class AuthError(DomainError):
    """401。`code` は unauthorized / invalid_credentials / invalid_refresh_token。"""

    http_status = 401
    default_code = "unauthorized"


class ForbiddenError(DomainError):
    """403。`code` は forbidden / account_disabled。"""

    http_status = 403
    default_code = "forbidden"


class NotFoundError(DomainError):
    """404 not_found。"""

    http_status = 404
    default_code = "not_found"


class ConflictError(DomainError):
    """409 conflict（管理コンソールの重複作成など。契約外の管理 API 用）。"""

    http_status = 409
    default_code = "conflict"


class RateLimitedError(DomainError):
    """429 rate_limited。"""

    http_status = 429
    default_code = "rate_limited"
