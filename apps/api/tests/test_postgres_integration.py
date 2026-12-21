import asyncio
from datetime import datetime, timedelta, timezone
from typing import cast

import pytest
from litestar.testing import TestClient
from psycopg import Error as PsycopgError
from sqlalchemy import select
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain import Ad, AdImage, Category, PasswordResetToken, Session, User, UserRole
from app.services.session_service import SessionService


def _register(client: TestClient, email: str = "user@example.com") -> None:
    response = client.post(
        "/auth/register",
        json={"email": email, "display_name": "User", "password": "secret-password"},
    )
    assert response.status_code == 201


def _seed_category(db_session_factory: async_sessionmaker[AsyncSession]) -> int:
    async def run() -> int:
        async with db_session_factory.begin() as session:
            category = Category(name="Dogs", slug="dogs")
            session.add(category)
            await session.flush()
            return category.id

    return asyncio.run(run())


def _assert_aware_utc(value: datetime | None) -> None:
    assert value is not None
    assert value.tzinfo is not None
    assert value.utcoffset() == timedelta(0)


@pytest.mark.parametrize("price_minor", [2**31, 2**63 - 1])
def test_http_persists_and_returns_large_prices(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    price_minor: int,
) -> None:
    category_id = _seed_category(db_session_factory)
    _register(client)

    response = client.post(
        "/ads",
        json={
            "title": "Puppy",
            "description": "Healthy puppy",
            "contacts": "@owner",
            "price_minor": price_minor,
            "category_id": category_id,
        },
    )

    assert response.status_code == 201
    ad_id = response.json()["id"]
    assert client.get(f"/ads/{ad_id}").json()["price_minor"] == price_minor

    async def load_price() -> int:
        async with db_session_factory() as session:
            ad = await session.get(Ad, ad_id)
            assert ad is not None
            return ad.price_minor

    assert asyncio.run(load_price()) == price_minor


@pytest.mark.asyncio
async def test_database_rejects_negative_price(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with db_session_factory() as session:
        owner = User(
            email="owner@example.com",
            display_name="Owner",
            password_hash="hashed-password",
        )
        category = Category(name="Dogs", slug="dogs")
        session.add_all([owner, category])
        await session.flush()
        session.add(
            Ad(
                title="Puppy",
                description="Healthy puppy",
                contacts="@owner",
                price_minor=-1,
                category_id=category.id,
                owner_id=owner.id,
            )
        )

        with pytest.raises(IntegrityError) as exc_info:
            await session.flush()

    orig = exc_info.value.orig
    assert isinstance(orig, PsycopgError)
    assert orig.diag.constraint_name == "ck_ad_price_minor_nonnegative"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("position", "size_bytes", "storage_key", "sqlstate", "constraint_name"),
    [
        (0, 100, "second.png", "23505", "uq_ad_image_ad_id_position"),
        (-1, 100, "second.png", "23514", "ck_ad_image_position_nonnegative"),
        (1, 0, "second.png", "23514", "ck_ad_image_size_positive"),
        (1, -1, "second.png", "23514", "ck_ad_image_size_positive"),
        (1, 100, "first.png", "23505", "ad_image_storage_key_key"),
    ],
)
async def test_database_enforces_ad_image_constraints(
    db_session_factory: async_sessionmaker[AsyncSession],
    position: int,
    size_bytes: int,
    storage_key: str,
    sqlstate: str,
    constraint_name: str,
) -> None:
    async with db_session_factory.begin() as session:
        owner = User(
            email="owner@example.com",
            display_name="Owner",
            password_hash="hashed-password",
        )
        category = Category(name="Dogs", slug="dogs")
        session.add_all([owner, category])
        await session.flush()
        ad = Ad(
            title="Puppy",
            description="Healthy puppy",
            contacts="@owner",
            price_minor=100,
            category_id=category.id,
            owner_id=owner.id,
        )
        session.add(ad)
        await session.flush()
        session.add(
            AdImage(
                ad_id=ad.id,
                storage_key="first.png",
                original_filename="first.png",
                content_type="image/png",
                size_bytes=100,
                position=0,
            )
        )
        ad_id = ad.id

    async with db_session_factory() as session:
        session.add(
            AdImage(
                ad_id=ad_id,
                storage_key=storage_key,
                original_filename="second.png",
                content_type="image/png",
                size_bytes=size_bytes,
                position=position,
            )
        )
        with pytest.raises(IntegrityError) as exc_info:
            await session.commit()

    orig = exc_info.value.orig
    assert isinstance(orig, PsycopgError)
    assert orig.sqlstate == sqlstate
    assert orig.diag.constraint_name == constraint_name


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("token_model", "constraint_name"),
    [
        (Session, "ix_session_token_hash"),
        (PasswordResetToken, "ix_password_reset_token_token_hash"),
    ],
)
async def test_database_rejects_duplicate_token_hashes(
    db_session_factory: async_sessionmaker[AsyncSession],
    token_model: type[Session] | type[PasswordResetToken],
    constraint_name: str,
) -> None:
    expires_at = datetime.now(timezone.utc) + timedelta(days=1)
    async with db_session_factory.begin() as session:
        user = User(
            email="user@example.com",
            display_name="User",
            password_hash="hashed-password",
        )
        session.add(user)
        await session.flush()
        session.add(token_model(user_id=user.id, token_hash="duplicate", expires_at=expires_at))
        user_id = user.id

    async with db_session_factory() as session:
        session.add(token_model(user_id=user_id, token_hash="duplicate", expires_at=expires_at))
        with pytest.raises(IntegrityError) as exc_info:
            await session.flush()

    orig = exc_info.value.orig
    assert isinstance(orig, PsycopgError)
    assert orig.sqlstate == "23505"
    assert orig.diag.constraint_name == constraint_name


@pytest.mark.asyncio
async def test_database_rejects_invalid_user_role(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with db_session_factory() as session:
        session.add(
            User(
                email="user@example.com",
                display_name="User",
                password_hash="hashed-password",
                role=cast(UserRole, "administrator"),
            )
        )

        with pytest.raises(DataError) as exc_info:
            await session.flush()

    orig = exc_info.value.orig
    assert isinstance(orig, PsycopgError)
    assert orig.sqlstate == "22P02"


@pytest.mark.asyncio
async def test_database_rejects_category_self_parent(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with db_session_factory() as session:
        category = Category(name="Dogs", slug="dogs")
        session.add(category)
        await session.flush()
        category.parent_id = category.id

        with pytest.raises(IntegrityError) as exc_info:
            await session.flush()

    orig = exc_info.value.orig
    assert isinstance(orig, PsycopgError)
    assert orig.diag.constraint_name == "ck_category_parent_not_self"


@pytest.mark.asyncio
async def test_persisted_timestamps_are_timezone_aware_utc(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with db_session_factory.begin() as session:
        user = User(
            email="user@example.com",
            display_name="User",
            password_hash="hashed-password",
        )
        category = Category(name="Dogs", slug="dogs")
        session.add_all([user, category])
        await session.flush()
        ad = Ad(
            title="Puppy",
            description="Healthy puppy",
            contacts="@owner",
            price_minor=100,
            category_id=category.id,
            owner_id=user.id,
        )
        auth_session = Session(
            user_id=user.id,
            token_hash="token-hash",
            expires_at=datetime.now(timezone.utc) + timedelta(days=1),
        )
        session.add_all([ad, auth_session])
        await session.flush()
        user_id = user.id
        ad_id = ad.id
        auth_session_id = auth_session.id

    async with db_session_factory() as session:
        persisted_user = await session.get(User, user_id)
        persisted_ad = await session.get(Ad, ad_id)
        persisted_auth_session = await session.get(Session, auth_session_id)
        assert persisted_user is not None
        assert persisted_ad is not None
        assert persisted_auth_session is not None

        for value in (
            persisted_user.created_at,
            persisted_user.updated_at,
            persisted_ad.created_at,
            persisted_ad.updated_at,
            persisted_auth_session.created_at,
            persisted_auth_session.expires_at,
        ):
            _assert_aware_utc(value)


def test_session_creation_failure_rolls_back_http_registration(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fail_create_for_user(self: SessionService, user_id: int) -> str:
        raise RuntimeError("session creation failed")

    monkeypatch.setattr(SessionService, "create_for_user", fail_create_for_user)

    response = client.post(
        "/auth/register",
        json={
            "email": "user@example.com",
            "display_name": "User",
            "password": "secret-password",
        },
    )

    assert response.status_code == 500

    async def load_user() -> User | None:
        async with db_session_factory() as session:
            return await session.scalar(select(User).where(User.email == "user@example.com"))

    assert asyncio.run(load_user()) is None


def test_duplicate_email_returns_409_on_postgresql(client: TestClient) -> None:
    _register(client)

    response = client.post(
        "/auth/register",
        json={
            "email": "USER@example.com",
            "display_name": "Other user",
            "password": "other-secret-password",
        },
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "user already exists"
