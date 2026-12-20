import asyncio
from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from litestar.testing import TestClient
from scripts.test_database import temporary_database
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.asgi import create_app
from app.config import Settings
from app.db.engine import create_database_engine


@pytest.fixture()
def test_settings(monkeypatch, tmp_path: Path) -> Generator[Settings, None, None]:
    with temporary_database() as database_url:
        monkeypatch.setenv("APP_DATABASE_URL", database_url)
        monkeypatch.setenv("APP_MEDIA_ROOT", str(tmp_path / "media"))
        monkeypatch.setenv("APP_SESSION_COOKIE_SECURE", "false")
        yield Settings()


@pytest.fixture()
def db_session_factory(
    test_settings: Settings,
) -> Generator[async_sessionmaker[AsyncSession], None, None]:
    alembic_ini_path = Path(__file__).resolve().parents[1] / "alembic.ini"
    alembic_config = Config(str(alembic_ini_path))

    command.upgrade(alembic_config, "head")

    engine = create_database_engine(test_settings.database_url)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    try:
        yield session_factory
    finally:
        asyncio.run(engine.dispose())


@pytest.fixture()
def client(
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
) -> Generator[TestClient, None, None]:
    with TestClient(app=create_app(settings=test_settings)) as test_client:
        yield test_client
