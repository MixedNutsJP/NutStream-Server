"""ログイン失敗のレート制限（login_attempts）。

直近 `window` 内に `username` または `ip` で失敗が `max_fails` 以上なら 429。
失敗記録はリクエストのロールバックに巻き込まれないよう即時 commit する。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.domain.errors import RateLimitedError
from app.domain.ports import LoginRateLimiter
from app.infrastructure.db.models import LoginAttemptRow


class SqlLoginRateLimiter(LoginRateLimiter):
    def __init__(self, session: Session, window_minutes: int, max_fails: int) -> None:
        self._session = session
        self._window_minutes = window_minutes
        self._max_fails = max_fails

    def check(self, username: str, ip: str) -> None:
        threshold = datetime.now(UTC) - timedelta(minutes=self._window_minutes)
        recent_fails = (
            self._session.scalar(
                select(func.count())
                .select_from(LoginAttemptRow)
                .where(
                    LoginAttemptRow.attempted_at > threshold,
                    LoginAttemptRow.success.is_(False),
                    or_(
                        LoginAttemptRow.username == username,
                        LoginAttemptRow.ip_address == ip,
                    ),
                )
            )
            or 0
        )
        if recent_fails >= self._max_fails:
            raise RateLimitedError("試行回数が多すぎます。しばらく待ってください", code="rate_limited")

    def record(self, username: str, ip: str, success: bool) -> None:
        self._session.add(
            LoginAttemptRow(username=username, ip_address=ip, success=success)
        )
        self._session.commit()  # 失敗試行を確実に残す（後続の例外/ロールバックと独立）
