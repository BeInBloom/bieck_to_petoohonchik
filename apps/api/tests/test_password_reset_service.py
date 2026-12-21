from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain import NewPassword, RawPasswordResetToken, RawSessionToken, User
from app.domain.password_reset_token import PasswordResetToken
from app.repositories.password_reset_token_repository import PasswordResetTokenRepository
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.security.password_hasher import PasswordHasher
from app.security.password_reset_token_hasher import PasswordResetTokenHasher
from app.services.auth_service import AuthService
from app.services.exceptions import InvalidCredentialsError
from app.services.password_reset_service import (
    InvalidPasswordResetTokenError,
    PasswordResetEmail,
    PasswordResetService,
)
from app.services.session_service import SessionService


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


def _build_reset_service(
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
async def test_reset_request_does_not_create_token_or_send_email_for_missing_user(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with db_session_factory.begin() as session:
        message = await _build_reset_service(session).request_reset(email="  Missing@Example.COM ")

    async with db_session_factory() as session:
        assert await session.scalar(select(PasswordResetToken)) is None
    assert message is None


def test_password_reset_email_hides_raw_token_in_repr() -> None:
    message = PasswordResetEmail(
        email="user@example.com",
        raw_token=RawPasswordResetToken("secret-reset-token"),
    )

    assert "user@example.com" in repr(message)
    assert "secret-reset-token" not in repr(message)


@pytest.mark.asyncio
async def test_reset_is_single_use_hashes_token_and_revokes_all_sessions(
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
        message = await _build_reset_service(session).request_reset(email="  USER@example.COM ")

    assert message is not None
    assert message.email == "user@example.com"
    raw_token = message.raw_token
    token_hash = PasswordResetTokenHasher().hash(raw_token)

    async with db_session_factory() as session:
        persisted_token = await session.scalar(
            select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
        )
        assert persisted_token is not None
        assert persisted_token.token_hash != raw_token
        assert persisted_token.used_at is None
        assert persisted_token.expires_at > datetime.now(timezone.utc)

    async with db_session_factory() as session:
        await _build_reset_service(session).reset_password(
            raw_token=raw_token,
            new_password=NewPassword("new-password"),
        )

    async with db_session_factory() as session:
        with pytest.raises(InvalidPasswordResetTokenError):
            await _build_reset_service(session).reset_password(
                raw_token=raw_token,
                new_password=NewPassword("another-password"),
            )

    async with db_session_factory() as session:
        auth_service, session_service = _build_auth_service(session)
        assert (
            await session_service.get_active_session(RawSessionToken(registered.session_token))
            is None
        )
        assert await session_service.get_active_session(other_session_token) is None
        with pytest.raises(InvalidCredentialsError):
            await auth_service.login(email="user@example.com", password="old-password")
        logged_in = await auth_service.login(email="user@example.com", password="new-password")
        assert logged_in.user.id == registered.user.id


@pytest.mark.asyncio
async def test_expired_reset_token_is_rejected_without_changing_password(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with db_session_factory() as session:
        auth_service, _ = _build_auth_service(session)
        registered = await auth_service.register(
            email="user@example.com",
            display_name="User",
            password=NewPassword("old-password"),
        )
        message = await _build_reset_service(session).request_reset(email=registered.user.email)

    assert message is not None
    raw_token = message.raw_token
    async with db_session_factory.begin() as session:
        await session.execute(
            update(PasswordResetToken).values(
                expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)
            )
        )

    async with db_session_factory.begin() as session:
        with pytest.raises(InvalidPasswordResetTokenError):
            await _build_reset_service(session).reset_password(
                raw_token=raw_token,
                new_password=NewPassword("new-password"),
            )

    async with db_session_factory() as session:
        auth_service, _ = _build_auth_service(session)
        logged_in = await auth_service.login(email="user@example.com", password="old-password")
        assert logged_in.user.id == registered.user.id


@pytest.mark.asyncio
async def test_requesting_another_reset_invalidates_previous_token(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with db_session_factory.begin() as session:
        session.add(
            User(
                email="user@example.com",
                display_name="User",
                password_hash=await PasswordHasher().hash(NewPassword("old-password")),
            )
        )
    async with db_session_factory() as session:
        reset_service = _build_reset_service(session)
        first = await reset_service.request_reset(email="user@example.com")
    async with db_session_factory() as session:
        reset_service = _build_reset_service(session)
        second = await reset_service.request_reset(email="user@example.com")

    assert first is not None and second is not None
    async with db_session_factory.begin() as session:
        with pytest.raises(InvalidPasswordResetTokenError):
            await _build_reset_service(session).reset_password(
                raw_token=first.raw_token,
                new_password=NewPassword("new-password"),
            )
    async with db_session_factory() as session:
        await _build_reset_service(session).reset_password(
            raw_token=second.raw_token,
            new_password=NewPassword("new-password"),
        )


@pytest.mark.asyncio
async def test_inactive_user_reset_request_sends_no_email(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with db_session_factory.begin() as session:
        session.add(
            User(
                email="inactive@example.com",
                display_name="Inactive",
                password_hash="hashed-password",
                is_active=False,
            )
        )

    async with db_session_factory.begin() as session:
        message = await _build_reset_service(session).request_reset(email="inactive@example.com")

    assert message is None


@pytest.mark.asyncio
async def test_deactivation_permanently_revokes_only_the_users_reset_tokens(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with db_session_factory.begin() as session:
        user = User(
            email="user@example.com",
            display_name="User",
            password_hash="hashed-password",
        )
        other_user = User(
            email="other@example.com",
            display_name="Other",
            password_hash="hashed-password",
        )
        session.add_all([user, other_user])
        await session.flush()
        user_id = user.id
        other_user_id = other_user.id

    async with db_session_factory() as session:
        reset_service = _build_reset_service(session)
        message = await reset_service.request_reset(email=user.email)
        other_message = await reset_service.request_reset(email=other_user.email)

    assert message is not None
    assert other_message is not None

    async with db_session_factory.begin() as session:
        await session.execute(update(User).where(User.id == user_id).values(is_active=False))

    async with db_session_factory() as session:
        token = await session.scalar(
            select(PasswordResetToken).where(PasswordResetToken.user_id == user_id)
        )
        other_token = await session.scalar(
            select(PasswordResetToken).where(PasswordResetToken.user_id == other_user_id)
        )
        assert token is not None
        assert token.used_at is not None
        deactivated_used_at = token.used_at
        assert other_token is not None
        assert other_token.used_at is None

    async with db_session_factory.begin() as session:
        await session.execute(update(User).where(User.id == user_id).values(is_active=True))

    async with db_session_factory() as session:
        token = await session.scalar(
            select(PasswordResetToken).where(PasswordResetToken.user_id == user_id)
        )
        other_token = await session.scalar(
            select(PasswordResetToken).where(PasswordResetToken.user_id == other_user_id)
        )
        assert token is not None
        assert token.used_at == deactivated_used_at
        assert other_token is not None
        assert other_token.used_at is None

    async with db_session_factory.begin() as session:
        with pytest.raises(InvalidPasswordResetTokenError):
            await _build_reset_service(session).reset_password(
                raw_token=message.raw_token,
                new_password=NewPassword("new-password"),
            )
