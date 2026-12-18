import asyncio
import signal

from granian.constants import Interfaces
from granian.server.embed import Server

from app.asgi import app


async def run() -> None:
    server = Server(app, interface=Interfaces.ASGI)
    asyncio.get_running_loop().add_signal_handler(signal.SIGTERM, server.stop)
    await server.serve()


def main() -> None:
    asyncio.run(run())
