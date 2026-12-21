from unittest.mock import AsyncMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain import NewPassword, RawSessionToken, User
from app.repositories.password_reset_token_repository import (
    PasswordResetTokenRepository,
    PasswordResetTokenRepositoryContract,
)
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository, UserRepositoryContract
from app.security.password_hasher import PasswordHasher
from app.services.auth_service import AuthService
from app.services.exceptions import InvalidCredentialsError
from app.services.password_reset_service import (
    InvalidPasswordResetTokenError,
    PasswordResetService,
)
from app.services.session_service import SessionService, SessionServiceContract


def _build_auth_service(session: AsyncSession) -> tuple[AuthService, SessionService]:
    session_service = SessionService(SessionRepository(session))
    return (
        AuthService(
            UserRepository(session),
            session_service,
            PasswordHasher(),
            PasswordResetTokenRepository(session),
            session,
        ),
        session_service,
    )


@pytest.mark.asyncio
async def test_change_password_rejects_wrong_current_password_without_side_effects() -> None:
    user = User(
        id=7,
        email="user@example.com",
        display_name="User",
        password_hash="old-hash",
        is_active=True,
    )
    user_repository = AsyncMock(spec=UserRepositoryContract)
    user_repository.get_user_by_id_for_update.return_value = user
    session_service = AsyncMock(spec=SessionServiceContract)
    session_service.get_active_user_id.return_value = user.id
    password_hasher = AsyncMock(spec=PasswordHasher)
    password_hasher.verify.return_value = False
    password_reset_token_repository = AsyncMock(spec=PasswordResetTokenRepositoryContract)
    auth_service = AuthService(
        user_repository,
        session_service,
        password_hasher,
        password_reset_token_repository,
        AsyncMock(spec=AsyncSession),
    )

    with pytest.raises(InvalidCredentialsError):
        await auth_service.change_password(
            current_session_token=RawSessionToken("current-session"),
            current_password="wrong-password",
            new_password=NewPassword("new-password"),
        )

    password_hasher.hash.assert_not_awaited()
    session_service.get_active_user_id.assert_awaited_once_with("current-session")
    user_repository.get_user_by_id_for_update.assert_awaited_once_with(user.id)
    user_repository.update_password.assert_not_awaited()
    password_reset_token_repository.invalidate_active_tokens.assert_not_awaited()
    session_service.revoke_other_sessions.assert_not_awaited()


@pytest.mark.asyncio
async def test_change_password_keeps_current_session_and_revokes_other_sessions(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with db_session_factory() as session:
        auth_service, session_service = _build_auth_service(session)
        registered = await auth_service.register(
            email="user@example.com",
            display_name="User",
            password=NewPassword("old-password"),
        )
        other_session_token = await session_service.create_for_user(registered.user.id)
        await session.commit()

    async with db_session_factory() as session:
        auth_service, _ = _build_auth_service(session)
        await auth_service.change_password(
            current_session_token=RawSessionToken(registered.session_token),
            current_password="old-password",
            new_password=NewPassword("new-password"),
        )

    async with db_session_factory() as session:
        auth_service, session_service = _build_auth_service(session)
        current_user = await auth_service.get_current_user(
            RawSessionToken(registered.session_token)
        )
        assert current_user is not None
        assert current_user.id == registered.user.id
        assert await session_service.get_active_session(other_session_token) is None
        with pytest.raises(InvalidCredentialsError):
            await auth_service.login(email="user@example.com", password="old-password")
        logged_in = await auth_service.login(email="user@example.com", password="new-password")
        assert logged_in.user.id == registered.user.id


@pytest.mark.asyncio
async def test_change_password_invalidates_previously_issued_reset_tokens(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with db_session_factory() as session:
        auth_service, _ = _build_auth_service(session)
        registered = await auth_service.register(
            email="user@example.com",
            display_name="User",
            password=NewPassword("old-password"),
        )
        reset_service = PasswordResetService(
            UserRepository(session),
            PasswordResetTokenRepository(session),
            SessionService(SessionRepository(session)),
            PasswordHasher(),
            session,
        )
        message = await reset_service.request_reset(email=registered.user.email)

    assert message is not None
    raw_token = message.raw_token
    async with db_session_factory() as session:
        auth_service, _ = _build_auth_service(session)
        await auth_service.change_password(
            current_session_token=RawSessionToken(registered.session_token),
            current_password="old-password",
            new_password=NewPassword("new-password"),
        )

    async with db_session_factory.begin() as session:
        reset_service = PasswordResetService(
            UserRepository(session),
            PasswordResetTokenRepository(session),
            SessionService(SessionRepository(session)),
            PasswordHasher(),
            session,
        )
        with pytest.raises(InvalidPasswordResetTokenError):
            await reset_service.reset_password(
                raw_token=raw_token,
                new_password=NewPassword("reset-password"),
            )


@pytest.mark.asyncio
async def test_change_password_uses_only_current_session_identity() -> None:
    user = User(
        id=7,
        email="user@example.com",
        display_name="User",
        password_hash="old-hash",
        is_active=True,
    )
    other_user = User(
        id=99,
        email="other@example.com",
        display_name="Other",
        password_hash="other-hash",
        is_active=True,
    )
    user_repository = AsyncMock(spec=UserRepositoryContract)
    user_repository.get_user_by_id_for_update.return_value = user
    session_service = AsyncMock(spec=SessionServiceContract)
    session_service.get_active_user_id.return_value = user.id
    password_hasher = AsyncMock(spec=PasswordHasher)
    password_hasher.verify.return_value = True
    password_hasher.hash.return_value = "new-hash"
    password_reset_token_repository = AsyncMock(spec=PasswordResetTokenRepositoryContract)
    db_session = AsyncMock(spec=AsyncSession)
    auth_service = AuthService(
        user_repository,
        session_service,
        password_hasher,
        password_reset_token_repository,
        db_session,
    )

    await auth_service.change_password(
        current_session_token=RawSessionToken("user-seven-session"),
        current_password="old-password",
        new_password=NewPassword("new-password"),
    )

    session_service.get_active_user_id.assert_awaited_once_with("user-seven-session")
    user_repository.get_user_by_id_for_update.assert_awaited_once_with(user.id)
    user_repository.update_password.assert_awaited_once_with(user, "new-hash")
    assert all(
        call.args[0] is not other_user for call in user_repository.update_password.await_args_list
    )
    session_service.revoke_other_sessions.assert_awaited_once_with(
        user.id,
        "user-seven-session",
    )
    db_session.commit.assert_awaited_once_with()
