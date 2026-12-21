import asyncio
from unittest.mock import AsyncMock

import pytest
from litestar.testing import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain import NewPassword, Session, User
from app.domain.password_reset_token import PasswordResetToken
from app.security.password_hasher import PasswordHasher
from app.services.password_reset_mailer import SMTPPasswordResetMailer


def _seed_user(
    db_session_factory: async_sessionmaker[AsyncSession],
    *,
    email: str = "user@example.com",
    password: str = "secret-password",
    is_active: bool = True,
) -> None:
    async def run_test() -> None:
        async with db_session_factory() as session:
            session.add(
                User(
                    email=email,
                    display_name="User",
                    password_hash=await PasswordHasher().hash(NewPassword(password)),
                    is_active=is_active,
                )
            )
            await session.commit()

    asyncio.run(run_test())


def test_register_creates_user_and_sets_session_cookie(client: TestClient) -> None:
    response = client.post(
        "/auth/register",
        json={
            "email": "  User@Example.COM  ",
            "display_name": "  User  ",
            "password": "secret-password",
        },
    )

    assert response.status_code == 201
    assert response.json()["user"]["email"] == "user@example.com"
    assert response.json()["user"]["display_name"] == "User"
    assert "session=" in response.headers["set-cookie"]

    duplicate = client.post(
        "/auth/register",
        json={"email": "USER@example.com", "display_name": "User", "password": "secret-password"},
    )
    assert duplicate.status_code == 409


def test_register_rejects_email_invalid_after_casefold_without_persisting(
    client: TestClient, db_session_factory: async_sessionmaker[AsyncSession]
) -> None:
    response = client.post(
        "/auth/register",
        json={
            "email": "a@" + "ß" * 40 + ".de",
            "display_name": "User",
            "password": "secret-password",
        },
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "invalid email"
    assert "set-cookie" not in response.headers

    async def check_database() -> None:
        async with db_session_factory() as session:
            assert await session.scalar(select(User)) is None
            assert await session.scalar(select(Session)) is None

    asyncio.run(check_database())


@pytest.mark.parametrize("display_name", [" ", "x" * 129])
def test_register_rejects_invalid_display_name(
    client: TestClient,
    display_name: str,
) -> None:
    response = client.post(
        "/auth/register",
        json={
            "email": "user@example.com",
            "display_name": display_name,
            "password": "secret-password",
        },
    )

    assert response.status_code == 400


def test_register_returns_409_when_email_already_exists(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def seed_user() -> None:
        async with db_session_factory() as session:
            session.add(
                User(
                    email="user@example.com",
                    display_name="User",
                    password_hash="hashed-password",
                )
            )
            await session.commit()

    asyncio.run(seed_user())

    response = client.post(
        "/auth/register",
        json={
            "email": "user@example.com",
            "display_name": "User",
            "password": "secret-password",
        },
    )

    assert response.status_code == 409


def test_login_returns_user_and_sets_session_cookie(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _seed_user(db_session_factory)

    response = client.post(
        "/auth/login",
        json={
            "email": "user@example.com",
            "password": "secret-password",
        },
    )

    assert response.status_code == 200
    assert response.json()["user"]["email"] == "user@example.com"
    assert "session=" in response.headers["set-cookie"]


def test_failed_register_commit_returns_500_and_leaves_no_user_or_session(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with monkeypatch.context() as patch:
        patch.setattr(
            AsyncSession,
            "commit",
            AsyncMock(side_effect=RuntimeError("commit failed")),
        )
        response = client.post(
            "/auth/register",
            json={
                "email": "user@example.com",
                "display_name": "User",
                "password": "secret-password",
            },
        )

    assert response.status_code == 500

    async def check_rollback() -> None:
        async with db_session_factory() as session:
            assert await session.scalar(select(User)) is None
            assert await session.scalar(select(Session)) is None

    asyncio.run(check_rollback())


def test_failed_login_commit_returns_500_and_leaves_no_session(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_user(db_session_factory)

    with monkeypatch.context() as patch:
        patch.setattr(
            AsyncSession,
            "commit",
            AsyncMock(side_effect=RuntimeError("commit failed")),
        )
        response = client.post(
            "/auth/login",
            json={"email": "user@example.com", "password": "secret-password"},
        )

    assert response.status_code == 500

    async def check_rollback() -> None:
        async with db_session_factory() as session:
            assert await session.scalar(select(Session)) is None

    asyncio.run(check_rollback())


def test_login_returns_401_for_invalid_credentials(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _seed_user(db_session_factory)

    response = client.post(
        "/auth/login",
        json={
            "email": "user@example.com",
            "password": "wrong-password",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "invalid credentials"


def test_login_returns_401_for_missing_user(client: TestClient) -> None:
    response = client.post(
        "/auth/login",
        json={
            "email": "missing@example.com",
            "password": "secret-password",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "invalid credentials"
    assert "set-cookie" not in response.headers


def test_login_returns_401_for_inactive_user(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _seed_user(db_session_factory, is_active=False)

    response = client.post(
        "/auth/login",
        json={
            "email": "user@example.com",
            "password": "secret-password",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "invalid credentials"
    assert "set-cookie" not in response.headers


def test_me_returns_current_user_for_authenticated_client(client: TestClient) -> None:
    register_response = client.post(
        "/auth/register",
        json={
            "email": "user@example.com",
            "display_name": "User",
            "password": "secret-password",
        },
    )

    assert register_response.status_code == 201

    response = client.get("/auth/me")

    assert response.status_code == 200
    assert response.json()["email"] == "user@example.com"


def test_me_returns_401_when_not_authenticated(client: TestClient) -> None:
    response = client.get("/auth/me")

    assert response.status_code == 401


def test_me_returns_401_for_invalid_session_cookie(client: TestClient) -> None:
    client.cookies.set("session", "invalid-session-token")

    response = client.get("/auth/me")

    assert response.status_code == 401


def test_logout_clears_session_cookie_and_me_returns_401(client: TestClient) -> None:
    register_response = client.post(
        "/auth/register",
        json={
            "email": "user@example.com",
            "display_name": "User",
            "password": "secret-password",
        },
    )

    assert register_response.status_code == 201

    logout_response = client.post("/auth/logout")

    assert logout_response.status_code == 204
    assert "session=" in logout_response.headers["set-cookie"]
    assert "Max-Age=0" in logout_response.headers["set-cookie"]

    response = client.get("/auth/me")

    assert response.status_code == 401


def test_logout_is_idempotent_without_session_cookie(client: TestClient) -> None:
    response = client.post("/auth/logout")

    assert response.status_code == 204
    assert "session=" in response.headers["set-cookie"]
    assert "Max-Age=0" in response.headers["set-cookie"]


def test_secure_session_cookie(monkeypatch, db_session_factory) -> None:
    from app.asgi import create_app

    monkeypatch.setenv("APP_SESSION_COOKIE_SECURE", "true")
    with TestClient(create_app(), base_url="https://testserver.local") as client:
        response = client.post(
            "/auth/register",
            json={"email": "user@example.com", "display_name": "User", "password": "test-secret"},
        )
        for result in (response, client.post("/auth/logout")):
            cookie = result.headers["set-cookie"]
            assert "Secure" in cookie and "HttpOnly" in cookie and "SameSite=lax" in cookie


def test_auth_logs_status_without_secrets(client: TestClient, caplog) -> None:
    credentials = {"email": "private@example.com", "password": "secret-password"}
    registered = client.post("/auth/register", json={**credentials, "display_name": "User"})
    logged_in = client.post("/auth/login", json=credentials)
    assert "status_code=201" in caplog.text
    assert "status_code=200" in caplog.text
    for secret in (
        *credentials.values(),
        "$argon2",
        registered.cookies["session"],
        logged_in.cookies["session"],
    ):
        assert secret not in caplog.text


def test_server_error_is_logged_without_exception_contents(client, monkeypatch, caplog) -> None:
    async def fail_query(*args, **kwargs):
        raise RuntimeError("sensitive SQL parameters")

    monkeypatch.setattr(AsyncSession, "execute", fail_query)
    assert client.get("/health/db").status_code == 500
    assert "RuntimeError" in caplog.text
    assert "fail_query" in caplog.text
    assert "sensitive SQL parameters" not in caplog.text


def test_failed_password_change_commit_rolls_back_password_and_session_revocations(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert (
        client.post(
            "/auth/register",
            json={
                "email": "user@example.com",
                "display_name": "User",
                "password": "old-password",
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/auth/login",
            json={"email": "user@example.com", "password": "old-password"},
        ).status_code
        == 200
    )

    with monkeypatch.context() as patch:
        patch.setattr(
            AsyncSession,
            "commit",
            AsyncMock(side_effect=RuntimeError("commit failed")),
        )
        response = client.post(
            "/auth/password/change",
            json={"current_password": "old-password", "new_password": "new-password"},
        )

    assert response.status_code == 500

    async def check_rollback() -> None:
        async with db_session_factory() as session:
            user = await session.scalar(select(User))
            sessions = (await session.scalars(select(Session))).all()
            assert user is not None
            assert await PasswordHasher().verify(user.password_hash, "old-password") is True
            assert len(sessions) == 2
            assert all(persisted.revoked_at is None for persisted in sessions)

    asyncio.run(check_rollback())


def test_failed_reset_confirm_commit_rolls_back_password_token_and_session_revocations(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert (
        client.post(
            "/auth/register",
            json={
                "email": "user@example.com",
                "display_name": "User",
                "password": "old-password",
            },
        ).status_code
        == 201
    )
    send = AsyncMock()
    monkeypatch.setattr(SMTPPasswordResetMailer, "send_password_reset", send)
    assert (
        client.post(
            "/auth/password/reset",
            json={"email": "user@example.com"},
        ).status_code
        == 202
    )
    await_args = send.await_args
    assert await_args is not None
    raw_token = await_args.kwargs["raw_token"]

    with monkeypatch.context() as patch:
        patch.setattr(
            AsyncSession,
            "commit",
            AsyncMock(side_effect=RuntimeError("commit failed")),
        )
        response = client.post(
            "/auth/password/reset/confirm",
            json={"token": raw_token, "new_password": "new-password"},
        )

    assert response.status_code == 500

    async def check_rollback() -> None:
        async with db_session_factory() as session:
            user = await session.scalar(select(User))
            persisted_session = await session.scalar(select(Session))
            token = await session.scalar(select(PasswordResetToken))
            assert user is not None
            assert await PasswordHasher().verify(user.password_hash, "old-password") is True
            assert persisted_session is not None
            assert persisted_session.revoked_at is None
            assert token is not None
            assert token.used_at is None

    asyncio.run(check_rollback())


def test_smtp_failure_is_private_and_reset_can_be_requested_again(
    client, db_session_factory, monkeypatch, caplog
):
    _seed_user(db_session_factory)
    _seed_user(db_session_factory, email="inactive@example.com", is_active=False)
    send = AsyncMock(side_effect=OSError("sensitive SMTP body"))
    monkeypatch.setattr(SMTPPasswordResetMailer, "send_password_reset", send)
    for name in ("user", "inactive", "missing", "user"):
        result = client.post("/auth/password/reset", json={"email": f"{name}@example.com"})
        assert result.status_code == 202
        assert result.content == b""
    assert send.await_count == 2
    assert "Password reset delivery failed (OSError)" in caplog.text
    assert "sensitive SMTP body" not in caplog.text
    for call in send.await_args_list:
        assert call.kwargs["raw_token"] not in caplog.text


def test_failed_reset_commit_never_sends_email(client, db_session_factory, monkeypatch):
    _seed_user(db_session_factory)
    send = AsyncMock()
    monkeypatch.setattr(SMTPPasswordResetMailer, "send_password_reset", send)
    monkeypatch.setattr(
        AsyncSession, "commit", AsyncMock(side_effect=RuntimeError("commit failed"))
    )
    response = client.post("/auth/password/reset", json={"email": "user@example.com"})
    assert response.status_code == 500
    send.assert_not_awaited()

    async def check_rollback():
        async with db_session_factory() as session:
            assert await session.scalar(select(PasswordResetToken)) is None

    asyncio.run(check_rollback())
