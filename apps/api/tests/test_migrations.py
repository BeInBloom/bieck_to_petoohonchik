import asyncio
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from litestar.testing import TestClient
from psycopg import Error as PsycopgError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.asgi import create_app
from app.config import Settings
from app.db.engine import create_database_engine
from app.domain import Category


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


@pytest.mark.asyncio
async def test_foreign_keys_reject_missing_parent(db_session_factory) -> None:
    async with db_session_factory() as session:
        session.add(Category(name="Dogs", slug="dogs", parent_id=999))
        with pytest.raises(IntegrityError) as exc_info:
            await session.flush()

    orig = exc_info.value.orig
    assert isinstance(orig, PsycopgError)
    assert orig.sqlstate == "23503"
