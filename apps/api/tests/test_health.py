from litestar.testing import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.asgi import create_app


def test_healthcheck_returns_ok() -> None:
    with TestClient(app=create_app()) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_db_healthcheck_returns_ok(client: TestClient) -> None:
    response = client.get("/health/db")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}


def test_db_healthcheck_returns_unexpected_when_query_result_is_not_one(
    client: TestClient, monkeypatch
) -> None:
    class FakeResult:
        @staticmethod
        def scalar_one() -> int:
            return 0

    async def fake_execute(self, statement):
        return FakeResult()

    monkeypatch.setattr(AsyncSession, "execute", fake_execute)

    response = client.get("/health/db")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "unexpected"}
