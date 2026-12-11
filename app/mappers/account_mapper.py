"""CurrentUser ドメイン → UserOut スキーマ変換。"""

from __future__ import annotations

from app.domain.models import CurrentUser
from app.schemas.auth import UserOut


def to_user_out(user: CurrentUser) -> UserOut:
    return UserOut(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        permissions=list(user.permissions),
    )
