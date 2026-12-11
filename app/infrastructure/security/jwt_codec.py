"""ステートレス アクセストークン JWT（HS256）の発行・検証。

claims に `sub`(user_id) / `username` / `display_name` / `permissions` を内包し、
検証は署名 + 期限のみで DB 参照しない。境界の untyped payload は Pydantic で型付けし
`typing.Any` を内側へ漏らさない。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt
from pydantic import BaseModel, ConfigDict, ValidationError

from app.domain.errors import AuthError
from app.domain.models import AccessClaims, IssuedAccess
from app.domain.ports import AccessTokenCodec


class _ClaimsPayload(BaseModel):
    """JWT ペイロードの検証用モデル（境界で Any を排除）。"""

    model_config = ConfigDict(extra="ignore")

    sub: int
    username: str
    display_name: str
    permissions: list[str]


class JwtAccessTokenCodec(AccessTokenCodec):
    def __init__(self, secret: str, algorithm: str, ttl_seconds: int) -> None:
        self._secret = secret
        self._algorithm = algorithm
        self._ttl_seconds = ttl_seconds

    def issue(
        self, user_id: int, username: str, display_name: str, permissions: tuple[str, ...]
    ) -> IssuedAccess:
        now = datetime.now(UTC)
        payload: dict[str, str | int | list[str]] = {
            "sub": str(user_id),
            "username": username,
            "display_name": display_name,
            "permissions": list(permissions),
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(seconds=self._ttl_seconds)).timestamp()),
        }
        token = jwt.encode(payload, self._secret, algorithm=self._algorithm)
        return IssuedAccess(token=token, expires_in=self._ttl_seconds)

    def decode(self, token: str) -> AccessClaims:
        try:
            raw = jwt.decode(token, self._secret, algorithms=[self._algorithm])
            claims = _ClaimsPayload.model_validate(raw)
        except (jwt.PyJWTError, ValidationError) as exc:
            raise AuthError("アクセストークンが不正です") from exc
        return AccessClaims(
            user_id=claims.sub,
            username=claims.username,
            display_name=claims.display_name,
            permissions=tuple(claims.permissions),
        )
