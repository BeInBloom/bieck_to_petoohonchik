from hashlib import sha256

from app.domain import PasswordResetTokenHash, RawPasswordResetToken


class PasswordResetTokenHasher:
    def hash(self, raw_token: RawPasswordResetToken) -> PasswordResetTokenHash:
        return PasswordResetTokenHash(sha256(raw_token.encode("utf-8")).hexdigest())
