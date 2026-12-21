import asyncio
import subprocess
import sys

from litestar.testing import TestClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine

import app.asgi as asgi_module
from app.config import Settings


def test_importing_config_does_not_create_asgi_application() -> None:
    subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys\n"
            "import app\n"
            "import app.config\n"
            'assert "app.asgi" not in sys.modules\n'
            'assert "app.db.engine" not in sys.modules\n'
            'assert not hasattr(app, "app")\n',
        ],
        check=True,
        capture_output=True,
        text=True,
    )


def test_read_requests_do_not_commit_and_explicit_writes_commit_once(
    test_settings: Settings,
    db_session_factory,
    monkeypatch,
) -> None:
    create_engine = asgi_module.create_database_engine
    engines: list[AsyncEngine] = []

    def track_engine(database_url: str) -> AsyncEngine:
        engine = create_engine(database_url)
        engines.append(engine)
        return engine

    monkeypatch.setattr(asgi_module, "create_database_engine", track_engine)
    app = asgi_module.create_app(test_settings)
    commit_count = 0

    def count_commit(_: object) -> None:
        nonlocal commit_count
        commit_count += 1

    with TestClient(app=app) as client:
        sync_engine = engines[0].sync_engine
        event.listen(sync_engine, "commit", count_commit)
        try:
            assert client.get("/categories").status_code == 200
            assert commit_count == 0

            response = client.post(
                "/auth/register",
                json={
                    "email": "user@example.com",
                    "display_name": "User",
                    "password": "secret-password",
                },
            )
            assert response.status_code == 201
            assert commit_count == 1

            assert client.get("/auth/me").status_code == 200
            assert commit_count == 1
        finally:
            event.remove(sync_engine, "commit", count_commit)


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
