"""管理コンソールのアカウント操作。

CLI と重複するロジックだが、HTTP 管理 API 用に一覧/作成/PW変更/停止再開をユースケースとして束ねる。
永続化は `AccountAdminRepository`、ハッシュ生成は `PasswordHasher` に委譲する（コミットは呼び出し側=get_db）。
再スキャンは既存 `ScannerService` を再利用するため本サービスには含めない。
"""

from __future__ import annotations

from app.domain.errors import ConflictError, NotFoundError
from app.domain.models import Account
from app.domain.ports import AccountAdminRepository, PasswordHasher


class AccountAdminService:
    def __init__(self, accounts: AccountAdminRepository, passwords: PasswordHasher) -> None:
        self._accounts = accounts
        self._passwords = passwords

    def list_accounts(self) -> tuple[Account, ...]:
        return self._accounts.list_all()

    def create_account(
        self,
        username: str,
        password: str,
        display_name: str | None,
        permissions: tuple[str, ...],
    ) -> Account:
        if self._accounts.find_by_username(username) is not None:
            raise ConflictError(f"username '{username}' は既に存在します", code="username_exists")
        return self._accounts.create(
            username, self._passwords.hash(password), display_name, permissions
        )

    def set_password(self, username: str, password: str) -> Account:
        account = self._accounts.set_password(username, self._passwords.hash(password))
        if account is None:
            raise NotFoundError(f"username '{username}' が見つかりません")
        return account

    def set_disabled(self, username: str, disabled: bool) -> Account:
        account = self._accounts.set_disabled(username, disabled)
        if account is None:
            raise NotFoundError(f"username '{username}' が見つかりません")
        return account

    def delete_account(self, username: str) -> None:
        """アカウントを行削除する（停止とは別機能）。不在は 404。"""
        if not self._accounts.delete(username):
            raise NotFoundError(f"username '{username}' が見つかりません")
