"""アプリケーション イベントログ。

「誰が」「何をしたか」を意味のある形で記録する。可読テキストは通常ロガー経由で
`nutstream_*.log` と stdout に、構造化 JSON Lines は `events_*.jsonl` に出力する
（出力先の構成は `logging_setup.setup_logging` が行う）。

呼び出し側（application/api 層）はこのモジュールの関数を呼ぶだけでよい。
秘密情報（パスワード・トークン・ハッシュ）は渡さない。
"""

from __future__ import annotations

import logging

# JSON に載せる値の型（Any を使わない）。
EventValue = str | int | float | bool | None

_logger = logging.getLogger("nutstream.events")


def _emit(action: str, message: str, fields: dict[str, EventValue]) -> None:
    payload: dict[str, EventValue] = {"action": action, **fields}
    _logger.info(message, extra={"nutstream_event": payload})


# --- 認証 -------------------------------------------------------------------
def login_success(username: str, ip: str) -> None:
    _emit("login", f"ユーザ {username} がログイン (ip={ip})", {"username": username, "ip": ip})


def login_failure(username: str, ip: str) -> None:
    _emit(
        "login_failed",
        f"ログイン失敗: username={username} (ip={ip})",
        {"username": username, "ip": ip},
    )


def token_refresh(username: str) -> None:
    _emit("refresh", f"ユーザ {username} がトークンを更新", {"username": username})


def logout() -> None:
    _emit("logout", "ログアウト（リフレッシュトークンを失効）", {})


# --- 再生 -------------------------------------------------------------------
def play(username: str, track_id: int, title: str, codec: str, quality: str) -> None:
    _emit(
        "play",
        f"ユーザ {username} が 楽曲「{title}」(id={track_id}) を再生 (quality={quality})",
        {
            "username": username,
            "track_id": track_id,
            "title": title,
            "codec": codec,
            "quality": quality,
        },
    )


# --- 管理操作の監査 ---------------------------------------------------------
def admin_account(actor: str, action: str, target: str) -> None:
    """action: account_create / account_password / account_disable / account_enable。"""
    verb = {
        "account_create": "を作成",
        "account_password": "のパスワードを変更",
        "account_disable": "を停止",
        "account_enable": "を有効化",
        "account_delete": "を削除",
    }.get(action, action)
    _emit(action, f"管理者 {actor} がアカウント {target} {verb}",
          {"actor": actor, "target": target})


def admin_rescan(actor: str, scanned: int, inserted: int, updated: int, deleted: int) -> None:
    _emit(
        "rescan",
        f"管理者 {actor} が再スキャンを実行 "
        f"(scanned={scanned} inserted={inserted} updated={updated} deleted={deleted})",
        {
            "actor": actor,
            "scanned": scanned,
            "inserted": inserted,
            "updated": updated,
            "deleted": deleted,
        },
    )
