"""エンジン / セッション ファクトリ（遅延生成・import 時に接続しない）。"""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    settings = get_settings()
    # すべての DB 操作に上限を付ける。ロック待ち/半死 TCP でも
    # 無限ハングせず、詰まったクエリは例外で解放される。
    # keepalive で死んだ接続を早期検知し、pre_ping/recycle で stale を排除する。
    connect_args: dict[str, int | str] = {
        "connect_timeout": settings.db_connect_timeout_seconds,
        "options": (
            f"-c statement_timeout={settings.db_statement_timeout_ms} "
            f"-c lock_timeout={settings.db_lock_timeout_ms}"
        ),
        "keepalives": 1,
        "keepalives_idle": 30,
        "keepalives_interval": 10,
        "keepalives_count": 3,
    }
    return create_engine(
        settings.sqlalchemy_url,
        pool_pre_ping=True,
        pool_timeout=settings.db_pool_timeout_seconds,
        pool_recycle=settings.db_pool_recycle_seconds,
        connect_args=connect_args,
        future=True,
    )


@lru_cache(maxsize=1)
def _session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)


def new_session() -> Session:
    """新しい Session を1つ生成する（ライフサイクル管理は呼び出し側）。"""
    return _session_factory()()


def get_session() -> Iterator[Session]:
    """リクエストスコープの Session を1つ払い出し、確実に閉じる。"""
    session = new_session()
    try:
        yield session
    finally:
        session.close()
