import asyncio
from concurrent.futures import ThreadPoolExecutor

from argon2 import PasswordHasher as Argon2PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.domain import NewPassword

_password_workers = ThreadPoolExecutor(max_workers=2, thread_name_prefix="argon2")


class PasswordHasher:
    def __init__(self, hasher: Argon2PasswordHasher | None = None) -> None:
        self._hasher = hasher or Argon2PasswordHasher()

    async def hash(self, password: NewPassword) -> str:
        return await asyncio.get_running_loop().run_in_executor(
            _password_workers, self._hasher.hash, password.value
        )

    async def verify(self, password_hash: str, password: str) -> bool:
        try:
            return await asyncio.get_running_loop().run_in_executor(
                _password_workers, self._hasher.verify, password_hash, password
            )
        except VerifyMismatchError:
            return False

    def needs_rehash(self, password_hash: str) -> bool:
        return self._hasher.check_needs_rehash(password_hash)
