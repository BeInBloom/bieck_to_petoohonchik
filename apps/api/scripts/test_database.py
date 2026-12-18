import os
from collections.abc import Iterator
from contextlib import contextmanager
from uuid import uuid4

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

DEFAULT_TEST_DATABASE_ADMIN_URL = "postgresql+psycopg://pets:pets@127.0.0.1:5432/postgres"


@contextmanager
def temporary_database() -> Iterator[str]:
    admin_url = make_url(os.environ.get("TEST_DATABASE_ADMIN_URL", DEFAULT_TEST_DATABASE_ADMIN_URL))
    database_name = f"pets_test_{uuid4().hex}"
    database_url = admin_url.set(drivername="postgresql+psycopg", database=database_name)
    connection_url = admin_url.set(drivername="postgresql").render_as_string(hide_password=False)

    with psycopg.connect(connection_url, autocommit=True) as connection:
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database_name)))
        try:
            yield database_url.render_as_string(hide_password=False)
        finally:
            connection.execute(
                sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(database_name))
            )
