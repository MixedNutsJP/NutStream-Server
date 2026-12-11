"""Werkzeug(scrypt) 自前ハッシュ生成・照合の単体テスト。"""

from __future__ import annotations

from app.infrastructure.security.password_verifier import WerkzeugPasswordHasher
from werkzeug.security import generate_password_hash

_hasher = WerkzeugPasswordHasher()


def test_hash_then_verify_roundtrip() -> None:
    stored = _hasher.hash("s3cret")
    assert stored != "s3cret"  # 平文で保存しない
    assert _hasher.verify(stored, "s3cret") is True
    assert _hasher.verify(stored, "wrong") is False


def test_hash_is_scrypt() -> None:
    assert _hasher.hash("pw").startswith("scrypt:")  # Werkzeug 3.1.3 既定


def test_verify_accepts_pbkdf2_hash() -> None:
    stored = generate_password_hash("pw", method="pbkdf2:sha256")
    assert _hasher.verify(stored, "pw") is True
    assert _hasher.verify(stored, "nope") is False
