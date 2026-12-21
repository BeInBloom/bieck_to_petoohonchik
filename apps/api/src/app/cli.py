import asyncio
import signal

from granian.constants import Interfaces
from granian.server.embed import Server

from app.asgi import app


async def run() -> None:
    server = Server(app, interface=Interfaces.ASGI)
    loop = asyncio.get_running_loop()
    for stop_signal in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(stop_signal, server.stop)
    await server.serve()


def main() -> None:
    asyncio.run(run())
