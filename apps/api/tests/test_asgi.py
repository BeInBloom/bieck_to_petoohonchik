import asyncio

from litestar.testing import TestClient
from sqlalchemy.ext.asyncio import AsyncEngine

import app.asgi as asgi_module
from app.config import Settings


def test_sequential_create_app_disposes_both_engines(
    test_settings: Settings,
    monkeypatch,
) -> None:
    create_engine = asgi_module.create_database_engine
    original_dispose = AsyncEngine.dispose
    engines: list[AsyncEngine] = []
    disposed_engines: list[AsyncEngine] = []

    def tracked_create_engine(database_url: str) -> AsyncEngine:
        engine = create_engine(database_url)
        engines.append(engine)
        return engine

    async def tracked_dispose(engine: AsyncEngine) -> None:
        if engine in engines:
            disposed_engines.append(engine)
        await original_dispose(engine)

    monkeypatch.setattr(asgi_module, "create_database_engine", tracked_create_engine)
    monkeypatch.setattr(AsyncEngine, "dispose", tracked_dispose)

    try:
        for _ in range(2):
            with TestClient(app=asgi_module.create_app(test_settings)):
                pass

        assert len(engines) == 2
        assert disposed_engines.count(engines[0]) == 1
        assert disposed_engines.count(engines[1]) == 1
    finally:
        for engine in engines:
            if engine not in disposed_engines:
                asyncio.run(original_dispose(engine))
