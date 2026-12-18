import asyncio

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain import Session, User
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.security.password_hasher import PasswordHasher
from app.services.auth_service import AuthService
from app.services.exceptions import UserAlreadyExistsError
from app.services.models import AuthResult
from app.services.session_service import SessionService


def _build_auth_service(
    session: AsyncSession,
    *,
    password_hasher: PasswordHasher | None = None,
    user_repository: UserRepository | None = None,
) -> AuthService:
    return AuthService(
        user_repository or UserRepository(session),
        SessionService(SessionRepository(session)),
        password_hasher or PasswordHasher(),
    )


@pytest.mark.asyncio
async def test_concurrent_registration_has_one_success_and_one_duplicate_error(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    password_verified = asyncio.Barrier(2)

    class BarrierPasswordHasher(PasswordHasher):
        async def hash(self, password: str) -> str:
            password_hash = await super().hash(password)
            await password_verified.wait()
            return password_hash

    async def register() -> AuthResult:
        async with db_session_factory() as session:
            auth_service = _build_auth_service(
                session,
                password_hasher=BarrierPasswordHasher(),
            )
            try:
                result = await auth_service.register(
                    email="user@example.com",
                    display_name="User",
                    password="secret-password",
                )
            except Exception:
                await session.rollback()
                raise
            await session.commit()
            return result

    async with asyncio.timeout(30):
        results = await asyncio.gather(register(), register(), return_exceptions=True)

    successes = [result for result in results if isinstance(result, AuthResult)]
    errors = [result for result in results if isinstance(result, Exception)]
    assert len(successes) == 1
    assert len(errors) == 1
    assert isinstance(errors[0], UserAlreadyExistsError)

    async with db_session_factory() as session:
        user_count = await session.scalar(select(func.count()).select_from(User))
        session_count = await session.scalar(select(func.count()).select_from(Session))
    assert user_count == 1
    assert session_count == 1


@pytest.mark.asyncio
async def test_login_deactivation_race_token_stays_revoked_after_reactivation(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    password = "secret-password"
    password_hash = await PasswordHasher().hash(password)
    async with db_session_factory.begin() as session:
        user = User(
            email="user@example.com",
            display_name="User",
            password_hash=password_hash,
        )
        session.add(user)
        await session.flush()
        user_id = user.id

    password_verified = asyncio.Barrier(2)
    user_locked = asyncio.Event()

    class BarrierPasswordHasher(PasswordHasher):
        async def verify(self, password_hash: str, password: str) -> bool:
            verified = await super().verify(password_hash, password)
            await password_verified.wait()
            return verified

    class LockNotifyingUserRepository(UserRepository):
        async def get_user_by_id_for_update(self, id: int) -> User | None:
            locked_user = await super().get_user_by_id_for_update(id)
            user_locked.set()
            return locked_user

    async def deactivate() -> None:
        async with db_session_factory.begin() as session:
            await password_verified.wait()
            await user_locked.wait()
            await session.execute(update(User).where(User.id == user_id).values(is_active=False))

    async with asyncio.timeout(30):
        deactivation = asyncio.create_task(deactivate())
        async with db_session_factory() as login_session:
            auth_service = _build_auth_service(
                login_session,
                password_hasher=BarrierPasswordHasher(),
                user_repository=LockNotifyingUserRepository(login_session),
            )
            result = await auth_service.login(
                email="user@example.com",
                password=password,
            )
            await login_session.commit()
        await deactivation

        async with db_session_factory.begin() as session:
            await session.execute(update(User).where(User.id == user_id).values(is_active=True))

        async with db_session_factory() as session:
            auth_service = _build_auth_service(session)
            assert await auth_service.get_current_user(result.session_token) is None
            persisted_session = await session.scalar(select(Session))
            assert persisted_session is not None
            assert persisted_session.revoked_at is not None
