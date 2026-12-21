import asyncio
from types import SimpleNamespace
from typing import cast
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.engine import Result
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain import NormalizedEmail, User, UserRole
from app.repositories.user_repository import DuplicateUserEmailError, UserRepository


class _PostgresError(Exception):
    def __init__(self, sqlstate: str, constraint_name: str) -> None:
        super().__init__("database constraint violated")
        self.sqlstate = sqlstate
        self.diag = SimpleNamespace(constraint_name=constraint_name)


def _integrity_error(sqlstate: str, constraint_name: str) -> IntegrityError:
    database_error = _PostgresError(sqlstate, constraint_name)
    return IntegrityError("INSERT INTO user ...", {}, database_error)


@pytest.mark.asyncio
async def test_create_user_translates_postgresql_email_unique_violation() -> None:
    session = AsyncMock(spec=AsyncSession)
    session.flush.side_effect = _integrity_error("23505", "ix_user_email")

    with pytest.raises(DuplicateUserEmailError):
        await UserRepository(session).create_user(
            email=NormalizedEmail("user@example.com"),
            display_name="User",
            password_hash="hashed-password",
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("sqlstate", "constraint_name"),
    [("23505", "another_constraint"), ("23502", "ix_user_email")],
)
async def test_create_user_does_not_mask_other_integrity_errors(
    sqlstate: str,
    constraint_name: str,
) -> None:
    session = AsyncMock(spec=AsyncSession)
    integrity_error = _integrity_error(sqlstate, constraint_name)
    session.flush.side_effect = integrity_error

    with pytest.raises(IntegrityError) as exc_info:
        await UserRepository(session).create_user(
            email=NormalizedEmail("user@example.com"),
            display_name="User",
            password_hash="hashed-password",
        )

    assert exc_info.value is integrity_error


@pytest.mark.asyncio
async def test_get_user_by_id_for_update_uses_postgresql_row_lock() -> None:
    session = AsyncMock(spec=AsyncSession)
    result = Mock(spec=Result)
    result.scalar_one_or_none.return_value = None
    session.execute.return_value = result

    assert await UserRepository(session).get_user_by_id_for_update(7) is None

    statement = session.execute.await_args.args[0]
    compiled_statement = str(statement.compile(dialect=postgresql.dialect()))
    assert "FOR UPDATE" in compiled_statement


def test_create_user_persists_user(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def run_test() -> None:
        async with db_session_factory() as session:
            repository = UserRepository(session)

            created = await repository.create_user(
                email=NormalizedEmail("user@example.com"),
                display_name="User",
                password_hash="hashed-password",
            )
            await session.commit()

            assert created.id is not None
            assert created.role == UserRole.USER

        async with db_session_factory() as session:
            persisted = await session.get(User, created.id)

            assert persisted is not None
            assert persisted.email == "user@example.com"
            assert persisted.display_name == "User"
            assert persisted.password_hash == "hashed-password"
            assert persisted.role == UserRole.USER

    asyncio.run(run_test())


def test_get_user_by_id_returns_user(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def run_test() -> None:
        async with db_session_factory() as session:
            user = User(
                email="user@example.com",
                display_name="User",
                password_hash="hashed-password",
            )
            session.add(user)
            await session.commit()

        async with db_session_factory() as session:
            repository = UserRepository(session)

            found = await repository.get_user_by_id(user.id)

            assert found is not None
            assert found.id == user.id
            assert found.email == "user@example.com"

    asyncio.run(run_test())


def test_get_user_by_email_returns_user(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def run_test() -> None:
        async with db_session_factory() as session:
            user = User(
                email="user@example.com",
                display_name="User",
                password_hash="hashed-password",
            )
            session.add(user)
            await session.commit()

        async with db_session_factory() as session:
            repository = UserRepository(session)

            found = await repository.get_user_by_email(NormalizedEmail("user@example.com"))

            assert found is not None
            assert found.id == user.id
            assert found.email == "user@example.com"

    asyncio.run(run_test())


def test_get_user_by_email_returns_none_when_missing(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def run_test() -> None:
        async with db_session_factory() as session:
            repository = UserRepository(session)

            found = await repository.get_user_by_email(NormalizedEmail("missing@example.com"))

            assert found is None

    asyncio.run(run_test())


@pytest.mark.asyncio
async def test_non_email_integrity_error_is_not_a_duplicate_user(db_session_factory) -> None:
    async with db_session_factory() as session:
        with pytest.raises(IntegrityError):
            await UserRepository(session).create_user(
                email=NormalizedEmail("user@example.com"),
                display_name=cast(str, None),
                password_hash="hash",
            )
