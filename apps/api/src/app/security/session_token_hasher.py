from hashlib import sha256

from app.domain import RawSessionToken, SessionTokenHash


class SessionTokenHasher:
    def hash(self, raw_token: RawSessionToken) -> SessionTokenHash:
        return SessionTokenHash(sha256(raw_token.encode("utf-8")).hexdigest())
