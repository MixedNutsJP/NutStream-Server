"""依存性注入プロバイダ（DB セッション・認可・サービス組立）。

`get_current_principal` はステートレス: JWT claims のみで認可し DB を参照しない。
"""

from __future__ import annotations

from collections.abc import Iterator

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.application.account_admin_service import AccountAdminService
from app.application.auth_service import AuthService
from app.application.cover_service import CoverService
from app.application.library_service import LibraryService
from app.application.scanner_service import ScannerService
from app.application.stream_service import StreamService
from app.config import Settings, get_settings
from app.domain.errors import AuthError, ForbiddenError
from app.domain.models import AccessClaims
from app.domain.ports import AccessTokenCodec
from app.infrastructure.db.session import new_session
from app.infrastructure.repositories.account_repository import SqlAccountRepository
from app.infrastructure.repositories.login_rate_limiter import SqlLoginRateLimiter
from app.infrastructure.repositories.refresh_token_repository import SqlRefreshTokenRepository
from app.infrastructure.repositories.tombstone_repository import SqlTombstoneRepository
from app.infrastructure.repositories.track_repository import SqlTrackRepository
from app.infrastructure.scanner.cover_extractor import PillowCoverExtractor
from app.infrastructure.scanner.file_walker import FsFileWalker
from app.infrastructure.scanner.library_scanner import LibraryScanner
from app.infrastructure.scanner.tag_reader import MutagenTagReader
from app.infrastructure.security.jwt_codec import JwtAccessTokenCodec
from app.infrastructure.security.password_verifier import WerkzeugPasswordHasher
from app.infrastructure.security.refresh_token_service import OpaqueRefreshTokenService
from app.infrastructure.streaming.variant_store import FsVariantStore

_MUSIC_READ = "music.read"
_MUSIC_ADMIN = "music.admin"
_BEARER_PREFIX = "Bearer "


def get_db() -> Iterator[Session]:
    """リクエストスコープの Session。正常終了で commit、例外で rollback、最後に close。"""
    session = new_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_access_codec() -> AccessTokenCodec:
    settings: Settings = get_settings()
    return JwtAccessTokenCodec(
        secret=settings.jwt_secret.get_secret_value(),
        algorithm=settings.jwt_algorithm,
        ttl_seconds=settings.access_token_ttl_seconds,
    )


def get_auth_service(session: Session = Depends(get_db)) -> AuthService:
    settings = get_settings()
    return AuthService(
        accounts=SqlAccountRepository(session),
        passwords=WerkzeugPasswordHasher(),
        access=JwtAccessTokenCodec(
            secret=settings.jwt_secret.get_secret_value(),
            algorithm=settings.jwt_algorithm,
            ttl_seconds=settings.access_token_ttl_seconds,
        ),
        refresh=OpaqueRefreshTokenService(
            SqlRefreshTokenRepository(session),
            ttl_days=settings.refresh_token_ttl_days,
            token_prefix=settings.refresh_token_prefix,
        ),
        limiter=SqlLoginRateLimiter(
            session,
            window_minutes=settings.login_rate_window_minutes,
            max_fails=settings.login_rate_max_fails,
        ),
    )


def get_current_principal(
    authorization: str | None = Header(default=None),
    codec: AccessTokenCodec = Depends(get_access_codec),
) -> AccessClaims:
    """`Authorization: Bearer <jwt>` を検証して claims を返す（未提示は 401）。"""
    if authorization is None or not authorization.startswith(_BEARER_PREFIX):
        raise AuthError("認証が必要です", code="unauthorized")
    token = authorization[len(_BEARER_PREFIX) :].strip()
    return codec.decode(token)


def require_music_read(
    principal: AccessClaims = Depends(get_current_principal),
) -> AccessClaims:
    """ライブラリ/ストリーミングの認可。`music.read` 無しは 403（04 §2.6）。"""
    if _MUSIC_READ not in principal.permissions:
        raise ForbiddenError("music.read 権限がありません")
    return principal


def require_admin(
    principal: AccessClaims = Depends(get_current_principal),
) -> AccessClaims:
    """管理コンソールの認可。`music.admin` 無しは 403。ステートレス（DB 参照なし）。"""
    if _MUSIC_ADMIN not in principal.permissions:
        raise ForbiddenError("music.admin 権限がありません")
    return principal


def get_account_admin_service(session: Session = Depends(get_db)) -> AccountAdminService:
    return AccountAdminService(SqlAccountRepository(session), WerkzeugPasswordHasher())


def get_scanner_service(session: Session = Depends(get_db)) -> ScannerService:
    settings = get_settings()
    scanner = LibraryScanner(
        session=session,
        walker=FsFileWalker(),
        tags=MutagenTagReader(),
        covers=PillowCoverExtractor(settings.cover_cache_dir),
        music_root=settings.music_root,
    )
    return ScannerService(scanner)


def get_library_service(session: Session = Depends(get_db)) -> LibraryService:
    return LibraryService(SqlTrackRepository(session), SqlTombstoneRepository(session))


def get_cover_service(session: Session = Depends(get_db)) -> CoverService:
    settings = get_settings()
    return CoverService(
        SqlTrackRepository(session), PillowCoverExtractor(settings.cover_cache_dir)
    )


def get_stream_service(session: Session = Depends(get_db)) -> StreamService:
    settings = get_settings()
    return StreamService(
        SqlTrackRepository(session),
        FsVariantStore(settings.variant_cache_dir),
        settings.xaccel_location_prefix,
        settings.xaccel_variants_prefix,
    )

