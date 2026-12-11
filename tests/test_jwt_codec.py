"""アクセストークン JWT の発行・検証の単体テスト。"""

from __future__ import annotations

import pytest
from app.domain.errors import AuthError
from app.infrastructure.security.jwt_codec import JwtAccessTokenCodec

_SECRET = "nutstream-test-secret-key-0123456789abcdef"  # 32byte 以上（HS256 推奨長）


def _codec(ttl_seconds: int = 3600) -> JwtAccessTokenCodec:
    return JwtAccessTokenCodec(secret=_SECRET, algorithm="HS256", ttl_seconds=ttl_seconds)


def test_issue_decode_roundtrip() -> None:
    codec = _codec()
    issued = codec.issue(1, "alice", "アリス", ("music.read",))
    assert issued.expires_in == 3600
    claims = codec.decode(issued.token)
    assert claims.user_id == 1
    assert claims.username == "alice"
    assert claims.display_name == "アリス"
    assert claims.permissions == ("music.read",)


def test_bad_signature_raises_autherror() -> None:
    issued = _codec().issue(1, "u", "u", ())
    other = JwtAccessTokenCodec(
        secret="different-secret-key-0123456789abcdefghij", algorithm="HS256", ttl_seconds=3600
    )
    with pytest.raises(AuthError):
        other.decode(issued.token)


def test_expired_token_raises_autherror() -> None:
    codec = _codec(ttl_seconds=-1)  # 即時失効
    issued = codec.issue(1, "u", "u", ())
    with pytest.raises(AuthError):
        codec.decode(issued.token)


def test_garbage_token_raises_autherror() -> None:
    with pytest.raises(AuthError):
        _codec().decode("not-a-jwt")
