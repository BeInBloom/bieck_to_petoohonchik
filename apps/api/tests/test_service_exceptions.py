import logging
from collections.abc import Generator

import pytest
from litestar import Litestar, get
from litestar.testing import TestClient

from app.asgi import log_server_error
from app.http.service_exception_mapper import handle_service_error, service_exception_mapper
from app.services.ad_exceptions import (
    AdGalleryConflictError,
    AdNotFoundError,
    AdPermissionDeniedError,
    InvalidAdContactsError,
    InvalidAdImageError,
)
from app.services.auth_service import InvalidDisplayNameError, InvalidEmailError
from app.services.category_service import (
    CategoryConflictError,
    CategoryParentNotFoundError,
    InvalidCategoryHierarchyError,
    InvalidCategoryNameError,
)
from app.services.comment_service import CommentAdNotFoundError, InvalidCommentContentError
from app.services.exceptions import (
    CategoryNotFoundError,
    InvalidAdDataError,
    InvalidAdPriceError,
    InvalidCredentialsError,
    PermissionDeniedError,
    ServiceError,
    UserAlreadyExistsError,
)
from app.services.password_reset_service import InvalidPasswordResetTokenError

ERROR_CASES = [
    pytest.param(UserAlreadyExistsError(), 409, "user already exists", id="duplicate-user"),
    pytest.param(InvalidEmailError(), 400, "invalid email", id="email"),
    pytest.param(InvalidDisplayNameError(), 400, "invalid display name", id="display-name"),
    pytest.param(InvalidCredentialsError(), 401, "invalid credentials", id="credentials"),
    pytest.param(
        InvalidPasswordResetTokenError(),
        400,
        "invalid or expired password reset token",
        id="reset-token",
    ),
    pytest.param(InvalidAdDataError("bad title"), 400, "bad title", id="ad-title"),
    pytest.param(InvalidAdPriceError(), 400, "invalid ad price", id="ad-price"),
    pytest.param(InvalidAdContactsError("bad contacts"), 400, "bad contacts", id="ad-contacts"),
    pytest.param(InvalidAdImageError("bad image"), 400, "bad image", id="ad-image"),
    pytest.param(AdGalleryConflictError(), 409, "ad gallery has changed", id="gallery-conflict"),
    pytest.param(AdNotFoundError(), 404, "ad not found", id="ad-not-found"),
    pytest.param(AdPermissionDeniedError(), 403, "permission denied", id="ad-permission"),
    pytest.param(
        PermissionDeniedError("staff access required"), 403, "staff access required", id="staff"
    ),
    pytest.param(PermissionDeniedError(), 403, "permission denied", id="staff-permission"),
    pytest.param(CategoryNotFoundError(), 404, "category not found", id="category-not-found"),
    pytest.param(
        CategoryParentNotFoundError(),
        404,
        "parent category not found",
        id="parent-not-found",
    ),
    pytest.param(
        CategoryConflictError("category conflict"), 409, "category conflict", id="category-conflict"
    ),
    pytest.param(
        InvalidCategoryHierarchyError("invalid hierarchy"),
        400,
        "invalid hierarchy",
        id="category-hierarchy",
    ),
    pytest.param(InvalidCategoryNameError("invalid name"), 400, "invalid name", id="category-name"),
    pytest.param(CommentAdNotFoundError(), 404, "ad not found", id="comment-ad-not-found"),
    pytest.param(
        InvalidCommentContentError("invalid content"),
        400,
        "invalid content",
        id="comment-content",
    ),
]


def _build_client(error: ServiceError) -> TestClient:
    @get("/error")
    async def raise_service_error() -> None:
        raise error

    app = Litestar(
        route_handlers=[raise_service_error],
        exception_handlers={ServiceError: handle_service_error},
        after_exception=[log_server_error],
    )
    return TestClient(app)


@pytest.fixture()
def service_error_log(
    caplog: pytest.LogCaptureFixture,
) -> Generator[pytest.LogCaptureFixture, None, None]:
    logger = logging.getLogger("app.http")
    logger.addHandler(caplog.handler)
    try:
        with caplog.at_level(logging.ERROR, logger="app.http"):
            yield caplog
    finally:
        logger.removeHandler(caplog.handler)


@pytest.mark.parametrize(("error", "status_code", "detail"), ERROR_CASES)
def test_known_service_errors_preserve_http_contract_without_error_logs(
    error: ServiceError,
    status_code: int,
    detail: str,
    service_error_log: pytest.LogCaptureFixture,
) -> None:
    mapped = service_exception_mapper.to_http_exception(error)
    assert mapped is not None
    assert mapped.status_code == status_code
    assert mapped.detail == detail

    with _build_client(error) as client:
        response = client.get("/error")

    assert response.status_code == status_code
    assert response.json() == {"status_code": status_code, "detail": detail}
    assert "Server error" not in service_error_log.text


def test_unknown_service_error_is_generic_500_with_sanitized_log(
    service_error_log: pytest.LogCaptureFixture,
) -> None:
    secret = "sensitive SQL parameters and token"
    with _build_client(ServiceError(secret)) as client:
        response = client.get("/error")

    assert response.status_code == 500
    assert response.json() == {"status_code": 500, "detail": "Internal Server Error"}
    assert "Server error ServiceError" in service_error_log.text
    assert secret not in service_error_log.text


def test_unexpected_value_errors_are_not_mapped_to_client_errors() -> None:
    assert service_exception_mapper.to_http_exception(ValueError("internal error")) is None
