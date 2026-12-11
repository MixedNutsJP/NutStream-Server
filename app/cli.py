"""スキャン/アカウント管理 CLI エントリポイント。

使用例:
  python -m app.cli scan --verify
  python -m app.cli account create <username> [--display-name N] [--permission music.read] [--password PW]
  python -m app.cli account disable|enable <username>
  python -m app.cli account list
"""

from __future__ import annotations

import argparse
import getpass
from concurrent.futures import ThreadPoolExecutor, as_completed

from sqlalchemy.orm import Session

from app.config import get_settings
from app.domain.models import Quality, ScanReport
from app.infrastructure.db.session import get_engine
from app.infrastructure.repositories.account_repository import SqlAccountRepository
from app.infrastructure.scanner.cover_extractor import PillowCoverExtractor
from app.infrastructure.scanner.file_walker import FsFileWalker
from app.infrastructure.scanner.library_scanner import LibraryScanner
from app.infrastructure.scanner.mp3_transcoder import FfmpegMp3Transcoder
from app.infrastructure.scanner.tag_reader import MutagenTagReader
from app.infrastructure.security.password_verifier import WerkzeugPasswordHasher


def _run_scan() -> ScanReport:
    settings = get_settings()
    with Session(get_engine()) as session:
        scanner = LibraryScanner(
            session=session,
            walker=FsFileWalker(),
            tags=MutagenTagReader(),
            covers=PillowCoverExtractor(settings.cover_cache_dir),
            music_root=settings.music_root,
        )
        return scanner.scan()


def _print_report(report: ScanReport) -> None:
    print("--- scan report ---")
    print(f"scanned : {report.scanned}")
    print(f"inserted: {report.inserted}")
    print(f"updated : {report.updated}")
    print(f"skipped : {report.skipped}")
    print(f"deleted : {report.deleted}")
    print(f"artists : {report.artists}")
    print(f"albums  : {report.albums}")
    print(f"roster_album_artists: {report.roster_album_artists} (expected 0)")
    print(f"album_artist_rewrites: {report.album_artist_rewrites} (加工件数)")


def _verify(report: ScanReport) -> int:
    if report.roster_album_artists != 0:
        print(
            f"NG: album_artist に括弧ロスターが残存 {report.roster_album_artists} 件"
            "（0 であるべき）"
        )
        return 1
    print("OK: album_artist に末尾の括弧ロスターは残っていない。")
    return 0


def _cmd_scan(*, verify: bool) -> int:
    report = _run_scan()
    _print_report(report)
    return _verify(report) if verify else 0


# --- transcode（音質 variant 事前生成） ---------------------------


def _parse_qualities(spec: str) -> list[Quality]:
    """`middle,low` 等を Quality に解決。origin は生成対象外なので除外する。"""
    out: list[Quality] = []
    for token in spec.split(","):
        name = token.strip()
        if not name:
            continue
        try:
            quality = Quality(name)
        except ValueError:
            print(f"NG: 未知の quality '{name}'（origin/middle/low）")
            raise SystemExit(1) from None
        if quality is not Quality.ORIGIN and quality not in out:
            out.append(quality)
    return out


def _cmd_transcode(*, jobs: int, force: bool, dry_run: bool, qualities: list[Quality]) -> int:
    settings = get_settings()
    bitrates = {
        Quality.MIDDLE: settings.variant_middle_kbps,
        Quality.LOW: settings.variant_low_kbps,
    }
    transcoder = FfmpegMp3Transcoder(settings.music_root, settings.variant_cache_dir, bitrates)
    flac = [f for f in FsFileWalker().walk(settings.music_root) if f.rel_path.lower().endswith(".flac")]
    tasks = [
        (f.rel_path, q)
        for f in flac
        for q in qualities
        if force or transcoder.cached_path(f.rel_path, q) is None
    ]
    labels = "/".join(q.value for q in qualities)
    print(f"transcode: FLAC {len(flac)} 曲 × [{labels}] → 生成対象 {len(tasks)} 件 (jobs={jobs})")
    if dry_run:
        for rel, q in tasks[:20]:
            print(f"  would: {q.value}/{rel}")
        if len(tasks) > 20:
            print(f"  … 他 {len(tasks) - 20} 件")
        return 0

    ok = 0
    fail = 0
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = {pool.submit(transcoder.transcode, rel, q): (rel, q) for rel, q in tasks}
        for future in as_completed(futures):
            rel, q = futures[future]
            if future.result():
                ok += 1
            else:
                fail += 1
                print(f"  NG: {q.value}/{rel}")
    print(f"done: ok={ok} fail={fail}")
    return 0 if fail == 0 else 1


def _prompt_new_password() -> str:
    pw = getpass.getpass("Password: ")
    if not pw:
        print("NG: パスワードが空です")
        raise SystemExit(1)
    if pw != getpass.getpass("Confirm : "):
        print("NG: パスワードが一致しません")
        raise SystemExit(1)
    return pw


def _cmd_account_create(
    username: str, display_name: str | None, permissions: list[str], password: str | None
) -> int:
    pw = password if password is not None else _prompt_new_password()
    with Session(get_engine()) as session:
        repo = SqlAccountRepository(session)
        if repo.find_by_username(username) is not None:
            print(f"NG: username '{username}' は既に存在します")
            return 1
        account = repo.create(
            username, WerkzeugPasswordHasher().hash(pw), display_name, tuple(permissions)
        )
        session.commit()
        print(f"OK: account 作成 id={account.id} username={account.username} "
              f"permissions={list(account.permissions)}")
        return 0


def _cmd_account_set_disabled(username: str, disabled: bool) -> int:
    with Session(get_engine()) as session:
        account = SqlAccountRepository(session).set_disabled(username, disabled)
        if account is None:
            print(f"NG: username '{username}' が見つかりません")
            return 1
        session.commit()
        print(f"OK: {username} disabled={account.disabled}")
        return 0


def _cmd_account_list() -> int:
    with Session(get_engine()) as session:
        accounts = SqlAccountRepository(session).list_all()
    for a in accounts:
        print(
            f"{a.id}\t{a.username}\tdisabled={a.disabled}\t"
            f"perms={','.join(a.permissions)}\tname={a.display_name or ''}"
        )
    print(f"({len(accounts)} accounts)")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="nutstream", description="NutStream 管理 CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="ライブラリを差分スキャンする")
    scan.add_argument(
        "--verify",
        action="store_true",
        help="album_artist に括弧ロスターが残っていないかを検証（残っていれば失敗終了）",
    )

    transcode = sub.add_parser("transcode", help="音質 variant(mp3) を事前生成する")
    transcode.add_argument("--jobs", type=int, default=4, help="並列数（既定4）")
    transcode.add_argument("--force", action="store_true", help="既存 variant も再生成")
    transcode.add_argument("--dry-run", action="store_true", help="対象件数のみ表示")
    transcode.add_argument("--quality", default="middle,low", help="生成する段（既定 middle,low）")

    account = sub.add_parser("account", help="アカウント管理（作成/停止/一覧）")
    account_sub = account.add_subparsers(dest="account_cmd", required=True)
    create = account_sub.add_parser("create", help="アカウントを作成する")
    create.add_argument("username")
    create.add_argument("--display-name", default=None)
    create.add_argument(
        "--permission", action="append", dest="permissions", default=None,
        help="付与する権限（複数可）。省略時は music.read",
    )
    create.add_argument("--password", default=None, help="省略時は対話入力（推奨）")
    disable = account_sub.add_parser("disable", help="アカウントを停止する")
    disable.add_argument("username")
    enable = account_sub.add_parser("enable", help="アカウントの停止を解除する")
    enable.add_argument("username")
    account_sub.add_parser("list", help="アカウント一覧")

    return parser


def _run_account(args: argparse.Namespace) -> int:
    account_cmd: str = args.account_cmd
    if account_cmd == "create":
        username: str = args.username
        display_name: str | None = args.display_name
        raw_permissions: list[str] | None = args.permissions
        permissions = raw_permissions if raw_permissions else ["music.read"]
        password: str | None = args.password
        return _cmd_account_create(username, display_name, permissions, password)
    if account_cmd == "disable":
        return _cmd_account_set_disabled(str(args.username), True)
    if account_cmd == "enable":
        return _cmd_account_set_disabled(str(args.username), False)
    return _cmd_account_list()  # "list"


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    command: str = args.command
    if command == "scan":
        return _cmd_scan(verify=bool(args.verify))
    if command == "transcode":
        return _cmd_transcode(
            jobs=int(args.jobs),
            force=bool(args.force),
            dry_run=bool(args.dry_run),
            qualities=_parse_qualities(str(args.quality)),
        )
    if command == "account":
        return _run_account(args)
    parser.error(f"未知のコマンド: {command}")  # SystemExit（NoReturn）


if __name__ == "__main__":
    raise SystemExit(main())
