"""アカウントの永続化（accounts）。認証読み取り + 管理（作成/停止/一覧）。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import Account
from app.domain.ports import AccountAdminRepository
from app.infrastructure.db.models import AccountRow


def _to_account(row: AccountRow) -> Account:
    return Account(
        id=row.id,
        username=row.username,
        password_hash=row.password_hash,
        display_name=row.display_name,
        permissions=tuple(row.permissions),
        disabled=row.disabled,
    )


class SqlAccountRepository(AccountAdminRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def _row_by_username(self, username: str) -> AccountRow | None:
        return self._session.scalar(select(AccountRow).where(AccountRow.username == username))

    def find_by_username(self, username: str) -> Account | None:
        row = self._row_by_username(username)
        return _to_account(row) if row is not None else None

    def find_by_id(self, account_id: int) -> Account | None:
        row = self._session.get(AccountRow, account_id)
        return _to_account(row) if row is not None else None

    def create(
        self,
        username: str,
        password_hash: str,
        display_name: str | None,
        permissions: tuple[str, ...],
    ) -> Account:
        row = AccountRow(
            username=username,
            password_hash=password_hash,
            display_name=display_name,
            permissions=list(permissions),
        )
        self._session.add(row)
        self._session.flush()  # id 採番（コミットは呼び出し側）
        return _to_account(row)

    def set_disabled(self, username: str, disabled: bool) -> Account | None:
        row = self._row_by_username(username)
        if row is None:
            return None
        row.disabled = disabled
        self._session.flush()
        return _to_account(row)

    def set_password(self, username: str, password_hash: str) -> Account | None:
        row = self._row_by_username(username)
        if row is None:
            return None
        row.password_hash = password_hash
        self._session.flush()  # コミットは呼び出し側（get_db）
        return _to_account(row)

    def delete(self, username: str) -> bool:
        row = self._row_by_username(username)
        if row is None:
            return False
        self._session.delete(row)
        self._session.flush()  # コミットは呼び出し側（get_db）
        return True

    def list_all(self) -> tuple[Account, ...]:
        rows = self._session.scalars(select(AccountRow).order_by(AccountRow.username))
        return tuple(_to_account(r) for r in rows)
