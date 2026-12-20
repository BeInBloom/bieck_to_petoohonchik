"""Run an isolated API for the browser tests."""

import asyncio
import os
import signal
import sys
from tempfile import TemporaryDirectory

from alembic import command
from alembic.config import Config
from granian.constants import Interfaces
from granian.server.embed import Server
from test_database import temporary_database


async def serve(port: int) -> None:
    from app.asgi import app

    server = Server(app, port=port, interface=Interfaces.ASGI)
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, server.stop)
    try:
        await server.serve()
    finally:
        await app.state.db_engine.dispose()


if __name__ == "__main__":
    with (
        temporary_database() as database_url,
        TemporaryDirectory(prefix="litestar-e2e-media-") as media_root,
    ):
        os.environ.update(
            APP_DATABASE_URL=database_url,
            APP_SESSION_COOKIE_SECURE="false",
            APP_MEDIA_ROOT=media_root,
            APP_FRONTEND_URL="http://127.0.0.1:4173",
            APP_SMTP_HOST="127.0.0.1",
            APP_SMTP_PORT="1025",
            APP_SMTP_USE_TLS="false",
            APP_SMTP_USE_SSL="false",
        )
        from e2e_fixtures import seed_e2e_fixtures

        command.upgrade(Config("alembic.ini"), "head")
        asyncio.run(
            seed_e2e_fixtures(
                database_url,
                staff_email=os.environ["E2E_STAFF_EMAIL"],
                staff_password=os.environ["E2E_STAFF_PASSWORD"],
            )
        )
        asyncio.run(serve(int(sys.argv[1])))
