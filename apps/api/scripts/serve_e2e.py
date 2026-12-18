"""Run an isolated API for the browser tests."""

import asyncio
import os
import signal
import sys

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
    with temporary_database() as database_url:
        os.environ.update(
            APP_DATABASE_URL=database_url,
            APP_SESSION_COOKIE_SECURE="false",
        )
        command.upgrade(Config("alembic.ini"), "head")
        asyncio.run(serve(int(sys.argv[1])))
