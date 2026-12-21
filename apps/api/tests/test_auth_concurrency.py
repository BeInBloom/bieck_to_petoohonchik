import asyncio

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain import NewPassword, RawSessionToken, Session, User
from app.domain.password_reset_token import PasswordResetToken
from app.repositories.password_reset_token_repository import PasswordResetTokenRepository
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.security.password_hasher import PasswordHasher
from app.services.auth_service import AuthService
from app.services.exceptions import InvalidCredentialsError, UserAlreadyExistsError
from app.services.models import AuthResult
from app.services.password_reset_service import InvalidPasswordResetTokenError, PasswordResetService
from app.services.session_service import SessionService


class BlockingFirstVerificationPasswordHasher(PasswordHasher):
    def __init__(self) -> None:
        super().__init__()
        self.first_verification_finished = asyncio.Event()
        self.resume_verification = asyncio.Event()
        self._verification_count = 0

    async def verify(self, password_hash: str, password: str) -> bool:
        verified = await super().verify(password_hash, password)
        self._verification_count += 1
        if self._verification_count == 1:
            self.first_verification_finished.set()
            await self.resume_verification.wait()
        return verified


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
        PasswordResetTokenRepository(session),
        session,
    )


def _build_password_reset_service(
    session: AsyncSession,
) -> PasswordResetService:
    return PasswordResetService(
        UserRepository(session),
        PasswordResetTokenRepository(session),
        SessionService(SessionRepository(session)),
        PasswordHasher(),
        session,
    )


@pytest.mark.asyncio
async def test_concurrent_registration_has_one_success_and_one_duplicate_error(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    password_verified = asyncio.Barrier(2)

    class BarrierPasswordHasher(PasswordHasher):
        async def hash(self, password: NewPassword) -> str:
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
                    password=NewPassword("secret-password"),
                )
            except Exception:
                await session.rollback()
                raise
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
    password_hash = await PasswordHasher().hash(NewPassword(password))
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
    verification_count = 0

    class BarrierPasswordHasher(PasswordHasher):
        async def verify(self, password_hash: str, password: str) -> bool:
            nonlocal verification_count
            verified = await super().verify(password_hash, password)
            verification_count += 1
            if verification_count == 1:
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
        await deactivation

        async with db_session_factory.begin() as session:
            await session.execute(update(User).where(User.id == user_id).values(is_active=True))

        async with db_session_factory() as session:
            auth_service = _build_auth_service(session)
            assert (
                await auth_service.get_current_user(RawSessionToken(result.session_token)) is None
            )
            persisted_session = await session.scalar(select(Session))
            assert persisted_session is not None
            assert persisted_session.revoked_at is not None


@pytest.mark.asyncio
async def test_login_password_change_race_rejects_old_password_after_lock(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with db_session_factory() as session:
        auth_service = _build_auth_service(session)
        registered = await auth_service.register(
            email="user@example.com",
            display_name="User",
            password=NewPassword("old-password"),
        )

    password_hasher = BlockingFirstVerificationPasswordHasher()

    async def login_with_old_password() -> AuthResult | None:
        async with db_session_factory() as session:
            auth_service = _build_auth_service(session, password_hasher=password_hasher)
            try:
                result = await auth_service.login(
                    email="user@example.com",
                    password="old-password",
                )
            except InvalidCredentialsError:
                await session.rollback()
                return None
            return result

    async with asyncio.timeout(30):
        login_task = asyncio.create_task(login_with_old_password())
        await password_hasher.first_verification_finished.wait()

        async with db_session_factory() as session:
            auth_service = _build_auth_service(session)
            await auth_service.change_password(
                current_session_token=RawSessionToken(registered.session_token),
                current_password="old-password",
                new_password=NewPassword("new-password"),
            )

        password_hasher.resume_verification.set()
        result = await login_task

    assert result is None
    async with db_session_factory() as session:
        auth_service = _build_auth_service(session)
        current_user = await auth_service.get_current_user(
            RawSessionToken(registered.session_token)
        )
        assert current_user is not None
        session_count = await session.scalar(select(func.count()).select_from(Session))
        assert session_count == 1


@pytest.mark.asyncio
async def test_login_password_reset_race_rejects_old_password_after_lock(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with db_session_factory() as session:
        auth_service = _build_auth_service(session)
        registered = await auth_service.register(
            email="user@example.com",
            display_name="User",
            password=NewPassword("old-password"),
        )
        message = await _build_password_reset_service(session).request_reset(
            email=registered.user.email
        )

    assert message is not None
    raw_token = message.raw_token
    password_hasher = BlockingFirstVerificationPasswordHasher()

    async def login_with_old_password() -> AuthResult | None:
        async with db_session_factory() as session:
            auth_service = _build_auth_service(session, password_hasher=password_hasher)
            try:
                result = await auth_service.login(
                    email="user@example.com",
                    password="old-password",
                )
            except InvalidCredentialsError:
                await session.rollback()
                return None
            return result

    async with asyncio.timeout(30):
        login_task = asyncio.create_task(login_with_old_password())
        await password_hasher.first_verification_finished.wait()

        async with db_session_factory() as session:
            await _build_password_reset_service(session).reset_password(
                raw_token=raw_token,
                new_password=NewPassword("new-password"),
            )

        password_hasher.resume_verification.set()
        result = await login_task

    assert result is None
    async with db_session_factory() as session:
        active_session_count = await session.scalar(
            select(func.count()).select_from(Session).where(Session.revoked_at.is_(None))
        )
        assert active_session_count == 0


@pytest.mark.asyncio
async def test_reset_deactivation_race_token_stays_revoked_after_reactivation(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with db_session_factory.begin() as session:
        user = User(
            email="user@example.com",
            display_name="User",
            password_hash="hashed-password",
        )
        session.add(user)
        await session.flush()
        user_id = user.id

    async with db_session_factory() as session:
        message = await _build_password_reset_service(session).request_reset(
            email="user@example.com"
        )
    assert message is not None

    user_locked = asyncio.Event()
    reset_lock_attempted = asyncio.Event()

    class LockNotifyingUserRepository(UserRepository):
        async def get_user_by_id_for_update(self, id: int) -> User | None:
            reset_lock_attempted.set()
            return await super().get_user_by_id_for_update(id)

    async def reset_password() -> InvalidPasswordResetTokenError | None:
        await user_locked.wait()
        async with db_session_factory() as session:
            reset_service = PasswordResetService(
                LockNotifyingUserRepository(session),
                PasswordResetTokenRepository(session),
                SessionService(SessionRepository(session)),
                PasswordHasher(),
                session,
            )
            try:
                await reset_service.reset_password(
                    raw_token=message.raw_token,
                    new_password=NewPassword("new-password"),
                )
            except InvalidPasswordResetTokenError as error:
                await session.rollback()
                return error
        return None

    async with asyncio.timeout(30):
        reset_task = asyncio.create_task(reset_password())
        async with db_session_factory.begin() as session:
            locked_user = await session.scalar(
                select(User).where(User.id == user_id).with_for_update()
            )
            assert locked_user is not None
            user_locked.set()
            await reset_lock_attempted.wait()
            locked_user.is_active = False
            await session.flush()
        reset_error = await reset_task

        async with db_session_factory.begin() as session:
            await session.execute(update(User).where(User.id == user_id).values(is_active=True))

    assert isinstance(reset_error, InvalidPasswordResetTokenError)
    async with db_session_factory() as session:
        token = await session.scalar(select(PasswordResetToken))
        assert token is not None
        assert token.used_at is not None


@pytest.mark.asyncio
async def test_concurrent_reset_requests_leave_one_active_token(db_session_factory):
    async with db_session_factory.begin() as session:
        session.add(User(email="user@example.com", display_name="User", password_hash="hash"))

    barrier = asyncio.Barrier(2)

    async def request_link():
        async with db_session_factory() as session:
            await barrier.wait()
            result = await _build_password_reset_service(session).request_reset(
                email="user@example.com"
            )
            assert result is not None

    async with asyncio.timeout(10):
        await asyncio.gather(request_link(), request_link())
    async with db_session_factory() as session:
        tokens = (await session.scalars(select(PasswordResetToken))).all()
        assert len(tokens) == 2
        assert sum(token.used_at is None for token in tokens) == 1


@pytest.mark.asyncio
async def test_password_change_and_reset_serialize_on_user(db_session_factory):
    async with db_session_factory() as session:
        registered = await _build_auth_service(session).register(
            email="user@example.com", display_name="User", password=NewPassword("old-password")
        )
        message = await _build_password_reset_service(session).request_reset(
            email=registered.user.email
        )
        assert message is not None
        raw_token = message.raw_token

    barrier = asyncio.Barrier(2)

    async def change():
        async with db_session_factory() as session:
            await barrier.wait()
            await _build_auth_service(session).change_password(
                current_session_token=RawSessionToken(registered.session_token),
                current_password="old-password",
                new_password=NewPassword("changed-password"),
            )

    async def reset():
        async with db_session_factory() as session:
            await barrier.wait()
            await _build_password_reset_service(session).reset_password(
                raw_token=raw_token, new_password=NewPassword("reset-password")
            )

    async with asyncio.timeout(10):
        changed, reset_result = await asyncio.gather(change(), reset(), return_exceptions=True)
    assert (changed is None and isinstance(reset_result, InvalidPasswordResetTokenError)) or (
        isinstance(changed, InvalidCredentialsError) and reset_result is None
    )
    async with db_session_factory() as session:
        token = await session.scalar(select(PasswordResetToken))
        assert token is not None and token.used_at is not None
        current = await _build_auth_service(session).get_current_user(
            RawSessionToken(registered.session_token)
        )
        assert (current is not None) == (changed is None)
