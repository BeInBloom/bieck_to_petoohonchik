from unittest.mock import AsyncMock

import pytest
from litestar import Litestar
from litestar.di import Provide
from litestar.testing import TestClient

from app.config import Settings
from app.domain import NewPassword, RawPasswordResetToken, RawSessionToken, User
from app.http.controllers.auth import AuthController
from app.http.service_exception_mapper import handle_service_error
from app.services.auth_service import AuthServiceContract
from app.services.exceptions import InvalidCredentialsError, ServiceError
from app.services.password_reset_service import (
    InvalidPasswordResetTokenError,
    PasswordResetServiceContract,
)


def _build_client(
    auth_service: AsyncMock,
    password_reset_service: AsyncMock,
) -> TestClient:
    current_user = User(
        id=7,
        email="user@example.com",
        display_name="User",
        password_hash="hashed-password",
        is_active=True,
    )
    app = Litestar(
        route_handlers=[AuthController],
        exception_handlers={ServiceError: handle_service_error},
        dependencies={
            "settings": Provide(lambda: Settings(), sync_to_thread=False),
            "auth_service": Provide(lambda: auth_service, sync_to_thread=False),
            "password_reset_mailer": Provide(lambda: AsyncMock(), sync_to_thread=False),
            "password_reset_service": Provide(
                lambda: password_reset_service,
                sync_to_thread=False,
            ),
            "required_current_user": Provide(lambda: current_user, sync_to_thread=False),
        },
    )
    return TestClient(app)


@pytest.fixture()
def auth_service() -> AsyncMock:
    return AsyncMock(spec=AuthServiceContract)


@pytest.fixture()
def password_reset_service() -> AsyncMock:
    service = AsyncMock(spec=PasswordResetServiceContract)
    service.request_reset.return_value = None
    return service


def test_change_password_uses_current_user_and_session(
    auth_service: AsyncMock,
    password_reset_service: AsyncMock,
) -> None:
    with _build_client(auth_service, password_reset_service) as client:
        client.cookies.set("session", "current-session")
        response = client.post(
            "/auth/password/change",
            json={"current_password": "old-password", "new_password": "new-password"},
        )

    assert response.status_code == 204
    auth_service.change_password.assert_awaited_once_with(
        current_session_token=RawSessionToken("current-session"),
        current_password="old-password",
        new_password=NewPassword("new-password"),
    )


def test_change_password_requires_session_cookie(
    auth_service: AsyncMock,
    password_reset_service: AsyncMock,
) -> None:
    with _build_client(auth_service, password_reset_service) as client:
        response = client.post(
            "/auth/password/change",
            json={"current_password": "old-password", "new_password": "new-password"},
        )

    assert response.status_code == 401
    auth_service.change_password.assert_not_awaited()


def test_change_password_maps_invalid_current_password_to_401(
    auth_service: AsyncMock,
    password_reset_service: AsyncMock,
) -> None:
    auth_service.change_password.side_effect = InvalidCredentialsError()
    with _build_client(auth_service, password_reset_service) as client:
        client.cookies.set("session", "current-session")
        response = client.post(
            "/auth/password/change",
            json={"current_password": "wrong-password", "new_password": "new-password"},
        )

    assert response.status_code == 401
    assert response.json()["detail"] == "invalid credentials"


def test_reset_request_has_same_response_for_any_email(
    auth_service: AsyncMock,
    password_reset_service: AsyncMock,
) -> None:
    with _build_client(auth_service, password_reset_service) as client:
        existing = client.post("/auth/password/reset", json={"email": "user@example.com"})
        missing = client.post("/auth/password/reset", json={"email": "missing@example.com"})

    assert existing.status_code == missing.status_code == 202
    assert existing.content == missing.content == b""


def test_reset_confirm_returns_204_for_valid_token(
    auth_service: AsyncMock,
    password_reset_service: AsyncMock,
) -> None:
    with _build_client(auth_service, password_reset_service) as client:
        response = client.post(
            "/auth/password/reset/confirm",
            json={"token": "raw-token", "new_password": "new-password"},
        )

    assert response.status_code == 204
    password_reset_service.reset_password.assert_awaited_once_with(
        raw_token=RawPasswordResetToken("raw-token"),
        new_password=NewPassword("new-password"),
    )


def test_reset_confirm_rejects_invalid_used_or_expired_token(
    auth_service: AsyncMock,
    password_reset_service: AsyncMock,
) -> None:
    password_reset_service.reset_password.side_effect = InvalidPasswordResetTokenError()
    with _build_client(auth_service, password_reset_service) as client:
        response = client.post(
            "/auth/password/reset/confirm",
            json={"token": "invalid-token", "new_password": "new-password"},
        )

    assert response.status_code == 400
    assert response.json()["detail"] == "invalid or expired password reset token"


@pytest.mark.parametrize("path", ["/auth/password/change", "/auth/password/reset/confirm"])
@pytest.mark.parametrize(
    ("password_length", "expected_status"),
    [(7, 400), (8, 204), (256, 204), (257, 400)],
)
def test_new_password_length_boundaries(
    path: str,
    password_length: int,
    expected_status: int,
    auth_service: AsyncMock,
    password_reset_service: AsyncMock,
) -> None:
    new_password = "x" * password_length
    with _build_client(auth_service, password_reset_service) as client:
        client.cookies.set("session", "current-session")
        payload = (
            {"current_password": "old-password", "new_password": new_password}
            if path.endswith("change")
            else {"token": "raw-token", "new_password": new_password}
        )
        response = client.post(path, json=payload)

    assert response.status_code == expected_status
    if path.endswith("change"):
        if expected_status == 204:
            assert (
                auth_service.change_password.await_args.kwargs["new_password"].value == new_password
            )
        else:
            auth_service.change_password.assert_not_awaited()
    elif expected_status == 204:
        assert (
            password_reset_service.reset_password.await_args.kwargs["new_password"].value
            == new_password
        )
    else:
        password_reset_service.reset_password.assert_not_awaited()
