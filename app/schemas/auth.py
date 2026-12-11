"""認証スキーマ（契約 §2）。"""

from __future__ import annotations

from app.schemas.common import BaseSchema


class LoginRequest(BaseSchema):
    username: str
    password: str
    device_name: str | None = None


class UserOut(BaseSchema):
    """login / me の user オブジェクト（契約 §2.2 / §2.5）。"""

    id: int
    username: str
    display_name: str
    permissions: list[str]


class LoginResponse(BaseSchema):
    """POST /auth/login 200（契約 §2.2）。"""

    access_token: str
    refresh_token: str
    expires_in: int
    user: UserOut


class RefreshRequest(BaseSchema):
    refresh_token: str


class TokenResponse(BaseSchema):
    """POST /auth/refresh 200（契約 §2.3）。"""

    access_token: str
    refresh_token: str
    expires_in: int


class LogoutRequest(BaseSchema):
    refresh_token: str

