from hashlib import sha256


class PasswordResetTokenHasher:
    def hash(self, raw_token: str) -> str:
        return sha256(raw_token.encode("utf-8")).hexdigest()
