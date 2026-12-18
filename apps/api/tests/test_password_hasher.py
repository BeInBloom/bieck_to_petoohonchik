import asyncio
import threading
import time
from typing import Literal

import pytest
from argon2 import PasswordHasher as Argon2PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.security.password_hasher import PasswordHasher


@pytest.mark.asyncio
async def test_hash_returns_encoded_password() -> None:
    hasher = PasswordHasher()

    password_hash = await hasher.hash("secret-password")

    assert password_hash != "secret-password"
    assert password_hash.startswith("$argon2")


@pytest.mark.asyncio
async def test_verify_returns_true_for_matching_password() -> None:
    hasher = PasswordHasher()
    password_hash = await hasher.hash("secret-password")

    assert await hasher.verify(password_hash, "secret-password") is True


@pytest.mark.asyncio
async def test_verify_returns_false_for_invalid_password() -> None:
    hasher = PasswordHasher()
    password_hash = await hasher.hash("secret-password")

    assert await hasher.verify(password_hash, "wrong-password") is False


@pytest.mark.asyncio
async def test_hash_and_verify_share_two_worker_threads() -> None:
    loop_thread = threading.get_ident()
    workers = set()

    class RecordingHasher(Argon2PasswordHasher):
        def hash(self, password: str | bytes, *, salt: bytes | None = None) -> str:
            workers.add(threading.get_ident())
            time.sleep(0.02)
            return "encoded"

        def verify(self, hash: str | bytes, password: str | bytes) -> Literal[True]:
            if self.hash(password) != hash:
                raise VerifyMismatchError
            return True

    await asyncio.gather(
        *(PasswordHasher(RecordingHasher()).hash("password") for _ in range(4)),
        *(PasswordHasher(RecordingHasher()).verify("encoded", "password") for _ in range(4)),
    )
    assert loop_thread not in workers
    assert len(workers) == 2
