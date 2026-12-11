"""Werkzeug(scrypt) による自前パスワード生成・照合。

アカウント（accounts）用。平文パスワードのフォールバックは持たない。
`hash()` は CLI のアカウント作成が、`verify()` は AuthService.login が使う。
"""

from __future__ import annotations

from werkzeug.security import check_password_hash, generate_password_hash

from app.domain.ports import PasswordHasher, PasswordVerifier


class WerkzeugPasswordHasher(PasswordVerifier, PasswordHasher):
    def hash(self, password: str) -> str:
        return generate_password_hash(password)  # 既定 scrypt

    def verify(self, stored: str, presented: str) -> bool:
        return check_password_hash(stored, presented)
