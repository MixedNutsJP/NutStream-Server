"""管理コンソール スキーマ。契約外の管理 API。`Any` 不使用・extra 禁止。"""

from __future__ import annotations

from pydantic import Field

from app.schemas.common import BaseSchema


class AdminAccountOut(BaseSchema):
    """管理 API のアカウント表現（一覧・作成・更新の応答）。"""

    id: int
    username: str
    display_name: str | None
    permissions: list[str]
    disabled: bool


class CreateAccountRequest(BaseSchema):
    """POST /admin/accounts。`permissions` 省略時は既定 `music.read`。"""

    username: str = Field(min_length=1)
    password: str = Field(min_length=8)
    display_name: str | None = None
    permissions: list[str] | None = None


class SetPasswordRequest(BaseSchema):
    """PUT /admin/accounts/{username}/password。"""

    new_password: str = Field(min_length=8)


class RescanResponse(BaseSchema):
    """POST /admin/rescan の応答（差分スキャン件数 の ScanReport 由来）。"""

    scanned: int
    inserted: int
    updated: int
    skipped: int
    deleted: int
    artists: int
    albums: int
    roster_album_artists: int
    album_artist_rewrites: int
