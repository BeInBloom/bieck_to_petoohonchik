from app.domain import RawSessionToken
from app.security.session_token_hasher import SessionTokenHasher


def test_hash_returns_stable_digest() -> None:
    hasher = SessionTokenHasher()

    assert hasher.hash(RawSessionToken("raw-token")) == hasher.hash(RawSessionToken("raw-token"))


def test_hash_does_not_return_raw_token() -> None:
    hasher = SessionTokenHasher()

    assert hasher.hash(RawSessionToken("raw-token")) != "raw-token"
