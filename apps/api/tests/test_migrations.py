import asyncio
from datetime import datetime, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from litestar.testing import TestClient
from psycopg import Error as PsycopgError
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError

from app.asgi import create_app
from app.config import Settings
from app.db.engine import create_database_engine
from app.domain import Category, RawPasswordResetToken
from app.security.password_reset_token_hasher import PasswordResetTokenHasher


def test_alembic_upgrade_bootstraps_clean_database(test_settings: Settings) -> None:
    alembic_ini_path = Path(__file__).resolve().parents[1] / "alembic.ini"
    alembic_config = Config(str(alembic_ini_path))

    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
    command.check(alembic_config)

    with TestClient(app=create_app(settings=test_settings)) as client:
        health_response = client.get("/health/db")
        ads_response = client.get("/ads")

    assert health_response.status_code == 200
    assert health_response.json() == {"status": "ok", "db": "ok"}
    assert ads_response.status_code == 200
    assert ads_response.json() == {
        "items": [],
        "total": 0,
        "limit": 20,
        "offset": 0,
    }


def test_migration_backfills_contacts_for_existing_ads(test_settings: Settings) -> None:
    alembic_ini_path = Path(__file__).resolve().parents[1] / "alembic.ini"
    alembic_config = Config(str(alembic_ini_path))
    command.upgrade(alembic_config, "f31ea1d35207")

    async def seed_legacy_ad() -> None:
        engine = create_database_engine(test_settings.database_url)
        try:
            async with engine.begin() as connection:
                await connection.execute(
                    text(
                        'INSERT INTO "user" (id, email, display_name, password_hash) '
                        "VALUES (1, 'owner@example.com', 'Owner', 'hash')"
                    )
                )
                await connection.execute(
                    text("INSERT INTO category (id, name, slug) VALUES (1, 'Dogs', 'dogs')")
                )
                await connection.execute(
                    text(
                        "INSERT INTO ad "
                        "(id, title, description, price_minor, category_id, owner_id) "
                        "VALUES (1, 'Puppy', 'Healthy puppy', 100, 1, 1)"
                    )
                )
        finally:
            await engine.dispose()

    asyncio.run(seed_legacy_ad())
    command.upgrade(alembic_config, "head")

    async def load_migrated_ad() -> tuple[str, object]:
        engine = create_database_engine(test_settings.database_url)
        try:
            async with engine.connect() as connection:
                result = await connection.execute(
                    text("SELECT contacts, hidden_at FROM ad WHERE id = 1")
                )
                row = result.one()
                return row.contacts, row.hidden_at
        finally:
            await engine.dispose()

    contacts, hidden_at = asyncio.run(load_migrated_ad())
    assert contacts == "Contact information not provided"
    assert hidden_at is None
    command.check(alembic_config)


def test_password_reset_revoke_trigger_upgrade_and_downgrade(test_settings: Settings) -> None:
    alembic_ini_path = Path(__file__).resolve().parents[1] / "alembic.ini"
    alembic_config = Config(str(alembic_ini_path))
    session_trigger = "revoke_sessions_on_deactivation"
    reset_trigger = "revoke_password_reset_tokens_on_deactivation"

    async def load_trigger_objects() -> tuple[set[str], set[str]]:
        engine = create_database_engine(test_settings.database_url)
        try:
            async with engine.connect() as connection:
                trigger_result = await connection.execute(
                    text(
                        "SELECT tgname FROM pg_trigger "
                        "WHERE tgname IN (:session_trigger, :reset_trigger)"
                    ),
                    {"session_trigger": session_trigger, "reset_trigger": reset_trigger},
                )
                function_result = await connection.execute(
                    text(
                        "SELECT proname FROM pg_proc "
                        "WHERE proname IN (:session_trigger, :reset_trigger)"
                    ),
                    {"session_trigger": session_trigger, "reset_trigger": reset_trigger},
                )
                return set(trigger_result.scalars()), set(function_result.scalars())
        finally:
            await engine.dispose()

    command.upgrade(alembic_config, "b7c2a91e4d60")
    assert asyncio.run(load_trigger_objects()) == ({session_trigger}, {session_trigger})

    command.upgrade(alembic_config, "head")
    expected_objects = {session_trigger, reset_trigger}
    assert asyncio.run(load_trigger_objects()) == (expected_objects, expected_objects)

    command.downgrade(alembic_config, "b7c2a91e4d60")
    assert asyncio.run(load_trigger_objects()) == ({session_trigger}, {session_trigger})


@pytest.mark.asyncio
async def test_foreign_keys_reject_missing_parent(db_session_factory) -> None:
    async with db_session_factory() as session:
        session.add(Category(name="Dogs", slug="dogs", parent_id=999))
        with pytest.raises(IntegrityError) as exc_info:
            await session.flush()

    orig = exc_info.value.orig
    assert isinstance(orig, PsycopgError)
    assert orig.sqlstate == "23503"


def test_published_at_removal_upgrade_downgrade_upgrade(test_settings: Settings) -> None:
    alembic_ini_path = Path(__file__).resolve().parents[1] / "alembic.ini"
    alembic_config = Config(str(alembic_ini_path))

    async def published_at_exists() -> bool:
        engine = create_database_engine(test_settings.database_url)
        try:
            async with engine.connect() as connection:
                result = await connection.execute(
                    text(
                        "SELECT EXISTS ("
                        "SELECT 1 FROM information_schema.columns "
                        "WHERE table_schema = current_schema() "
                        "AND table_name = 'ad' AND column_name = 'published_at'"
                        ")"
                    )
                )
                return result.scalar_one()
        finally:
            await engine.dispose()

    command.upgrade(alembic_config, "c4d8e6f20a17")
    assert asyncio.run(published_at_exists()) is True

    command.upgrade(alembic_config, "head")
    assert asyncio.run(published_at_exists()) is False

    command.downgrade(alembic_config, "c4d8e6f20a17")
    assert asyncio.run(published_at_exists()) is True

    command.upgrade(alembic_config, "head")
    assert asyncio.run(published_at_exists()) is False
    command.check(alembic_config)


def test_backfill_revokes_only_unused_tokens_of_inactive_users(test_settings: Settings) -> None:
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    previous = "d9f2a4b7c613"
    command.upgrade(config, previous)
    token = RawPasswordResetToken("issued-before-deactivation")
    token_hash = PasswordResetTokenHasher().hash(token)
    engine = create_engine(test_settings.database_url)
    try:
        with engine.begin() as connection:
            connection.execute(
                text("""
                INSERT INTO "user" (id, email, display_name, password_hash, is_active)
                VALUES (1, 'inactive@example.com', 'Inactive', 'hash', false),
                       (2, 'active@example.com', 'Active', 'hash', true)
            """)
            )
            connection.execute(
                text("""
                INSERT INTO password_reset_token (user_id, token_hash, expires_at, used_at)
                VALUES (1, :hash, now() + interval '1 day', NULL),
                       (1, 'used', now() + interval '1 day', '2020-01-01 00:00:00+00'),
                       (2, 'active', now() + interval '1 day', NULL)
            """),
                {"hash": token_hash},
            )

        command.upgrade(config, "head")
        with engine.begin() as connection:
            tokens = dict(
                connection.execute(text("SELECT token_hash, used_at FROM password_reset_token"))
                .tuples()
                .all()
            )
            assert tokens[token_hash] is not None
            assert tokens["used"] == datetime(2020, 1, 1, tzinfo=timezone.utc)
            assert tokens["active"] is None
            connection.execute(text('UPDATE "user" SET is_active = true WHERE id = 1'))

        command.downgrade(config, previous)
        command.upgrade(config, "head")
        with TestClient(app=create_app(settings=test_settings)) as client:
            response = client.post(
                "/auth/password/reset/confirm",
                json={"token": token, "new_password": "new-password"},
            )
            assert response.status_code == 400
    finally:
        engine.dispose()
