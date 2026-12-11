"""共通スキーマ（基底とエラー形式）。"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class BaseSchema(BaseModel):
    """全スキーマの基底。未知フィールドを禁止する。"""

    model_config = ConfigDict(extra="forbid")


class ErrorBody(BaseSchema):
    """契約 §3 のエラー本体。"""

    code: str
    message: str


class ErrorResponse(BaseSchema):
    """`{ "error": { "code": ..., "message": ... } }`（契約 §3）。"""

    error: ErrorBody
