import asyncio

import pytest
from sqlalchemy.engine import make_url

from app.db.engine import create_database_engine


def test_create_database_engine_accepts_postgresql_psycopg_without_connecting() -> None:
    database_url = "postgresql+psycopg://pets:pets@invalid-host.invalid:5432/pets"

    engine = create_database_engine(database_url)
    try:
        assert engine.url == make_url(database_url)
    finally:
        asyncio.run(engine.dispose())


@pytest.mark.parametrize(
    "database_url",
    [
        "sqlite+pysqlite:///:memory:",
        "postgresql+asyncpg://pets:pets@127.0.0.1:5432/pets",
        "postgresql+psycopg2://pets:pets@127.0.0.1:5432/pets",
    ],
)
def test_create_database_engine_rejects_other_backends_and_drivers(
    database_url: str,
) -> None:
    with pytest.raises(ValueError, match="PostgreSQL with the psycopg driver"):
        create_database_engine(database_url)
