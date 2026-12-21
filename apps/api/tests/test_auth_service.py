import asyncio
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain import NewPassword, RawSessionToken, Session, User
from app.repositories.password_reset_token_repository import (
    PasswordResetTokenRepository,
    PasswordResetTokenRepositoryContract,
)
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import (
    DuplicateUserEmailError,
    UserRepository,
    UserRepositoryContract,
)
from app.security.password_hasher import PasswordHasher
from app.services.auth_service import AuthService, InvalidDisplayNameError, InvalidEmailError
from app.services.exceptions import InvalidCredentialsError, UserAlreadyExistsError
from app.services.models import AuthResult
from app.services.session_service import SessionService, SessionServiceContract


def _build_auth_service(session: AsyncSession) -> tuple[AuthService, SessionService]:
    user_repo = UserRepository(session)
    session_repo = SessionRepository(session)
    session_service = SessionService(session_repo)
    auth_service = AuthService(
        user_repo,
        session_service,
        PasswordHasher(),
        PasswordResetTokenRepository(session),
        session,
    )
    return auth_service, session_service


async def _count_sessions(session: AsyncSession) -> int:
    result = await session.execute(select(func.count()).select_from(Session))
    return result.scalar_one()


def test_auth_result_hides_raw_session_token_in_repr() -> None:
    result = AuthResult(
        user=User(
            email="user@example.com",
            display_name="User",
            password_hash="hashed-password",
        ),
        session_token=RawSessionToken("raw-session-token"),
    )

    assert "raw-session-token" not in repr(result)


@pytest.mark.asyncio
async def test_register_normalizes_email_and_converts_duplicate_error() -> None:
    user_repository = AsyncMock(spec=UserRepositoryContract)
    user_repository.create_user.side_effect = DuplicateUserEmailError()
    session_service = AsyncMock(spec=SessionServiceContract)
    password_hasher = AsyncMock(spec=PasswordHasher)
    password_hasher.hash.return_value = "hashed-password"
    auth_service = AuthService(
        user_repository,
        session_service,
        password_hasher,
        AsyncMock(spec=PasswordResetTokenRepositoryContract),
        AsyncMock(spec=AsyncSession),
    )

    with pytest.raises(UserAlreadyExistsError) as exc_info:
        await auth_service.register(
            email="  User@Example.COM  ",
            display_name="  User  ",
            password=NewPassword("secret-password"),
        )

    assert isinstance(exc_info.value.__cause__, DuplicateUserEmailError)
    user_repository.create_user.assert_awaited_once_with(
        email="user@example.com",
        display_name="User",
        password_hash="hashed-password",
    )
    session_service.create_for_user.assert_not_awaited()


@pytest.mark.asyncio
async def test_register_rejects_email_invalid_after_casefold_before_hashing() -> None:
    users = AsyncMock(spec=UserRepositoryContract)
    sessions = AsyncMock(spec=SessionServiceContract)
    hasher = AsyncMock(spec=PasswordHasher)
    service = AuthService(
        users,
        sessions,
        hasher,
        AsyncMock(spec=PasswordResetTokenRepositoryContract),
        AsyncMock(spec=AsyncSession),
    )

    with pytest.raises(InvalidEmailError):
        await service.register(
            email="a@" + "ß" * 40 + ".de", display_name="User", password=NewPassword("password")
        )

    hasher.hash.assert_not_awaited()
    users.create_user.assert_not_awaited()
    sessions.create_for_user.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("display_name", ["", " \t ", "x" * 129])
async def test_register_rejects_invalid_display_name_before_hashing(
    display_name: str,
) -> None:
    user_repository = AsyncMock(spec=UserRepositoryContract)
    session_service = AsyncMock(spec=SessionServiceContract)
    password_hasher = AsyncMock(spec=PasswordHasher)
    db_session = AsyncMock(spec=AsyncSession)
    auth_service = AuthService(
        user_repository,
        session_service,
        password_hasher,
        AsyncMock(spec=PasswordResetTokenRepositoryContract),
        db_session,
    )

    with pytest.raises(InvalidDisplayNameError):
        await auth_service.register(
            email="user@example.com",
            display_name=display_name,
            password=NewPassword("secret-password"),
        )

    password_hasher.hash.assert_not_awaited()
    user_repository.create_user.assert_not_awaited()
    session_service.create_for_user.assert_not_awaited()
    db_session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_login_missing_user_verifies_dummy_password_hash() -> None:
    user_repository = AsyncMock(spec=UserRepositoryContract)
    user_repository.get_user_by_email.return_value = None
    session_service = AsyncMock(spec=SessionServiceContract)
    password_hasher = AsyncMock(spec=PasswordHasher)
    password_hasher.verify.return_value = False
    auth_service = AuthService(
        user_repository,
        session_service,
        password_hasher,
        AsyncMock(spec=PasswordResetTokenRepositoryContract),
        AsyncMock(spec=AsyncSession),
    )

    with pytest.raises(InvalidCredentialsError):
        await auth_service.login(
            email="  Missing@Example.COM  ",
            password="secret-password",
        )

    user_repository.get_user_by_email.assert_awaited_once_with("missing@example.com")
    password_hash, password = password_hasher.verify.await_args.args
    assert password_hash.startswith("$argon2id$")
    assert password == "secret-password"
    user_repository.get_user_by_id_for_update.assert_not_awaited()
    session_service.create_for_user.assert_not_awaited()


@pytest.mark.asyncio
async def test_login_locks_user_after_password_verification() -> None:
    candidate = User(
        id=7,
        email="user@example.com",
        display_name="User",
        password_hash="hashed-password",
    )
    locked_user = User(
        id=7,
        email="user@example.com",
        display_name="User",
        password_hash="hashed-password",
        is_active=True,
    )
    user_repository = AsyncMock(spec=UserRepositoryContract)
    user_repository.get_user_by_email.return_value = candidate
    user_repository.get_user_by_id_for_update.return_value = locked_user
    session_service = AsyncMock(spec=SessionServiceContract)
    session_service.create_for_user.return_value = "session-token"
    password_hasher = AsyncMock(spec=PasswordHasher)
    password_hasher.verify.return_value = True
    auth_service = AuthService(
        user_repository,
        session_service,
        password_hasher,
        AsyncMock(spec=PasswordResetTokenRepositoryContract),
        AsyncMock(spec=AsyncSession),
    )

    result = await auth_service.login(
        email="  User@Example.COM  ",
        password="secret-password",
    )

    assert result.user is locked_user
    assert result.session_token == "session-token"
    user_repository.get_user_by_email.assert_awaited_once_with("user@example.com")
    assert password_hasher.verify.await_count == 2
    password_hasher.verify.assert_awaited_with("hashed-password", "secret-password")
    user_repository.get_user_by_id_for_update.assert_awaited_once_with(candidate.id)
    session_service.create_for_user.assert_awaited_once_with(locked_user.id)


@pytest.mark.asyncio
async def test_login_rechecks_current_password_hash_after_lock() -> None:
    candidate = User(
        id=7,
        email="user@example.com",
        display_name="User",
        password_hash="old-hash",
    )
    locked_user = User(
        id=7,
        email="user@example.com",
        display_name="User",
        password_hash="new-hash",
        is_active=True,
    )
    user_repository = AsyncMock(spec=UserRepositoryContract)
    user_repository.get_user_by_email.return_value = candidate
    user_repository.get_user_by_id_for_update.return_value = locked_user
    session_service = AsyncMock(spec=SessionServiceContract)
    password_hasher = AsyncMock(spec=PasswordHasher)
    password_hasher.verify.side_effect = [True, False]
    auth_service = AuthService(
        user_repository,
        session_service,
        password_hasher,
        AsyncMock(spec=PasswordResetTokenRepositoryContract),
        AsyncMock(spec=AsyncSession),
    )

    with pytest.raises(InvalidCredentialsError):
        await auth_service.login(email="user@example.com", password="old-password")

    assert [call.args[0] for call in password_hasher.verify.await_args_list] == [
        "old-hash",
        "new-hash",
    ]
    session_service.create_for_user.assert_not_awaited()


@pytest.mark.asyncio
async def test_login_rejects_user_deactivated_before_lock() -> None:
    candidate = User(
        id=7,
        email="user@example.com",
        display_name="User",
        password_hash="hashed-password",
    )
    deactivated_user = User(
        id=7,
        email="user@example.com",
        display_name="User",
        password_hash="hashed-password",
        is_active=False,
    )
    user_repository = AsyncMock(spec=UserRepositoryContract)
    user_repository.get_user_by_email.return_value = candidate
    user_repository.get_user_by_id_for_update.return_value = deactivated_user
    session_service = AsyncMock(spec=SessionServiceContract)
    password_hasher = AsyncMock(spec=PasswordHasher)
    password_hasher.verify.return_value = True
    auth_service = AuthService(
        user_repository,
        session_service,
        password_hasher,
        AsyncMock(spec=PasswordResetTokenRepositoryContract),
        AsyncMock(spec=AsyncSession),
    )

    with pytest.raises(InvalidCredentialsError):
        await auth_service.login(email="user@example.com", password="secret-password")

    session_service.create_for_user.assert_not_awaited()


def test_register_creates_user_and_session(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def run_test() -> None:
        async with db_session_factory() as session:
            auth_service, session_service = _build_auth_service(session)
            password_hasher = PasswordHasher()

            result = await auth_service.register(
                email="  User@Example.COM  ",
                display_name="User",
                password=NewPassword("secret-password"),
            )

            assert result.user.id is not None
            assert result.user.email == "user@example.com"
            assert result.user.display_name == "User"
            assert result.session_token
            assert (
                await password_hasher.verify(result.user.password_hash, "secret-password") is True
            )

            persisted_session = await session_service.get_active_session(
                RawSessionToken(result.session_token)
            )

            assert persisted_session is not None
            assert persisted_session.user_id == result.user.id

    asyncio.run(run_test())


def test_register_raises_when_email_already_exists(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def run_test() -> None:
        async with db_session_factory() as session:
            session.add(
                User(
                    email="user@example.com",
                    display_name="User",
                    password_hash="hashed-password",
                )
            )
            await session.commit()

        async with db_session_factory() as session:
            auth_service, _ = _build_auth_service(session)

            with pytest.raises(UserAlreadyExistsError):
                await auth_service.register(
                    email="  USER@example.COM  ",
                    display_name="User",
                    password=NewPassword("secret-password"),
                )

    asyncio.run(run_test())


def test_login_returns_user_and_session_for_valid_credentials(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def run_test() -> None:
        password_hasher = PasswordHasher()

        async with db_session_factory() as session:
            session.add(
                User(
                    email="user@example.com",
                    display_name="User",
                    password_hash=await password_hasher.hash(NewPassword("secret-password")),
                )
            )
            await session.commit()

        async with db_session_factory() as session:
            auth_service, session_service = _build_auth_service(session)

            result = await auth_service.login(
                email="  USER@example.COM  ",
                password="secret-password",
            )

            assert result.user.email == "user@example.com"
            assert result.session_token

            persisted_session = await session_service.get_active_session(
                RawSessionToken(result.session_token)
            )

            assert persisted_session is not None
            assert persisted_session.user_id == result.user.id

    asyncio.run(run_test())


def test_login_raises_for_missing_user(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def run_test() -> None:
        async with db_session_factory() as session:
            auth_service, _ = _build_auth_service(session)

            with pytest.raises(InvalidCredentialsError):
                await auth_service.login(
                    email="missing@example.com",
                    password="secret-password",
                )

            assert await _count_sessions(session) == 0

    asyncio.run(run_test())


def test_login_raises_for_invalid_password(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def run_test() -> None:
        password_hasher = PasswordHasher()

        async with db_session_factory() as session:
            session.add(
                User(
                    email="user@example.com",
                    display_name="User",
                    password_hash=await password_hasher.hash(NewPassword("secret-password")),
                )
            )
            await session.commit()

        async with db_session_factory() as session:
            auth_service, _ = _build_auth_service(session)

            with pytest.raises(InvalidCredentialsError):
                await auth_service.login(
                    email="user@example.com",
                    password="wrong-password",
                )

            assert await _count_sessions(session) == 0

    asyncio.run(run_test())


def test_login_raises_for_inactive_user(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def run_test() -> None:
        password_hasher = PasswordHasher()

        async with db_session_factory() as session:
            session.add(
                User(
                    email="user@example.com",
                    display_name="User",
                    password_hash=await password_hasher.hash(NewPassword("secret-password")),
                    is_active=False,
                )
            )
            await session.commit()

        async with db_session_factory() as session:
            auth_service, _ = _build_auth_service(session)

            with pytest.raises(InvalidCredentialsError):
                await auth_service.login(
                    email="user@example.com",
                    password="secret-password",
                )

            assert await _count_sessions(session) == 0

    asyncio.run(run_test())


def test_logout_revokes_session(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def run_test() -> None:
        async with db_session_factory() as session:
            auth_service, _ = _build_auth_service(session)

            registered = await auth_service.register(
                email="user@example.com",
                display_name="User",
                password=NewPassword("secret-password"),
            )

        async with db_session_factory() as session:
            auth_service, session_service = _build_auth_service(session)

            await auth_service.logout(RawSessionToken(registered.session_token))

            active_session = await session_service.get_active_session(
                RawSessionToken(registered.session_token)
            )

            assert active_session is None

    asyncio.run(run_test())


def test_get_current_user_returns_user_for_active_session(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def run_test() -> None:
        async with db_session_factory() as session:
            auth_service, _ = _build_auth_service(session)

            registered = await auth_service.register(
                email="user@example.com",
                display_name="User",
                password=NewPassword("secret-password"),
            )

        async with db_session_factory() as session:
            auth_service, _ = _build_auth_service(session)

            current_user = await auth_service.get_current_user(
                RawSessionToken(registered.session_token)
            )

            assert current_user is not None
            assert current_user.id == registered.user.id
            assert current_user.email == "user@example.com"

    asyncio.run(run_test())


def test_get_current_user_returns_none_for_invalid_session(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def run_test() -> None:
        async with db_session_factory() as session:
            auth_service, _ = _build_auth_service(session)

            current_user = await auth_service.get_current_user(RawSessionToken("invalid-token"))

            assert current_user is None

    asyncio.run(run_test())


@pytest.mark.asyncio
async def test_deactivation_revokes_all_sessions_even_after_reactivation(db_session_factory):
    async with db_session_factory() as session:
        auth, sessions = _build_auth_service(session)
        registered = await auth.register(
            email="user@example.com", display_name="User", password=NewPassword("secret-password")
        )
        other_token = await sessions.create_for_user(registered.user.id)
        await session.commit()

    async with db_session_factory.begin() as session:
        await session.execute(update(User).values(is_active=False))
        auth, sessions = _build_auth_service(session)
        for token in (registered.session_token, other_token):
            assert await sessions.get_active_session(RawSessionToken(token)) is None

        # The service must also deny access if an unrevoked token exists.
        late_token = await sessions.create_for_user(registered.user.id)
        assert await auth.get_current_user(late_token) is None
        await sessions.revoke_by_token(late_token)

    async with db_session_factory() as session:
        await session.execute(update(User).values(is_active=True))
        await session.commit()
        auth, _ = _build_auth_service(session)
        for token in (registered.session_token, other_token):
            assert await auth.get_current_user(RawSessionToken(token)) is None
        result = await auth.login(email="user@example.com", password="secret-password")
        assert await auth.get_current_user(RawSessionToken(result.session_token)) is not None
