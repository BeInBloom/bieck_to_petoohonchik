import asyncio
import threading
import time
from typing import Literal

import pytest
from argon2 import PasswordHasher as Argon2PasswordHasher
from argon2.exceptions import VerifyMismatchError

from app.domain import NewPassword
from app.security.password_hasher import PasswordHasher


@pytest.mark.asyncio
async def test_hash_returns_encoded_password() -> None:
    hasher = PasswordHasher()

    password_hash = await hasher.hash(NewPassword("secret-password"))

    assert password_hash != "secret-password"
    assert password_hash.startswith("$argon2")


@pytest.mark.asyncio
async def test_verify_returns_true_for_matching_password() -> None:
    hasher = PasswordHasher()
    password_hash = await hasher.hash(NewPassword("secret-password"))

    assert await hasher.verify(password_hash, "secret-password") is True


@pytest.mark.asyncio
async def test_verify_returns_false_for_invalid_password() -> None:
    hasher = PasswordHasher()
    password_hash = await hasher.hash(NewPassword("secret-password"))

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
        *(PasswordHasher(RecordingHasher()).hash(NewPassword("password")) for _ in range(4)),
        *(PasswordHasher(RecordingHasher()).verify("encoded", "password") for _ in range(4)),
    )
    assert loop_thread not in workers
    assert len(workers) == 2


@pytest.mark.parametrize("password_length", [7, 257])
def test_new_password_rejects_values_outside_supported_length(password_length: int) -> None:
    with pytest.raises(ValueError, match="between 8 and 256"):
        NewPassword("x" * password_length)


@pytest.mark.parametrize("password_length", [8, 256])
def test_new_password_accepts_length_boundaries(password_length: int) -> None:
    password = NewPassword("x" * password_length)

    assert password.value == "x" * password_length


def test_new_password_preserves_whitespace_and_hides_value_in_repr() -> None:
    password = NewPassword(" 12345678 ")

    assert password.value == " 12345678 "
    assert repr(password) == "NewPassword()"
    assert password.value not in repr(password)
