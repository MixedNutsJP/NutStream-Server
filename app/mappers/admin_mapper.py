"""管理コンソール向け変換（ドメイン → 管理 API スキーマ）。"""

from __future__ import annotations

from app.domain.models import Account, ScanReport
from app.schemas.admin import AdminAccountOut, RescanResponse


def to_admin_account_out(account: Account) -> AdminAccountOut:
    return AdminAccountOut(
        id=account.id,
        username=account.username,
        display_name=account.display_name,
        permissions=list(account.permissions),
        disabled=account.disabled,
    )


def to_rescan_response(report: ScanReport) -> RescanResponse:
    return RescanResponse(
        scanned=report.scanned,
        inserted=report.inserted,
        updated=report.updated,
        skipped=report.skipped,
        deleted=report.deleted,
        artists=report.artists,
        albums=report.albums,
        roster_album_artists=report.roster_album_artists,
        album_artist_rewrites=report.album_artist_rewrites,
    )
