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


async def serve(port: int) -> None:
    from app.asgi import app

    server = Server(app, port=port, interface=Interfaces.ASGI)
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, server.stop)
    await server.serve()


if __name__ == "__main__":
    with TemporaryDirectory(prefix="pets-e2e-") as directory:
        os.environ.update(
            APP_DATA_DIR=directory, APP_SQLITE_FILENAME="e2e.db", APP_SESSION_COOKIE_SECURE="false"
        )
        command.upgrade(Config("alembic.ini"), "head")
        asyncio.run(serve(int(sys.argv[1])))
