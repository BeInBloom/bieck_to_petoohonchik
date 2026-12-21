from collections.abc import Callable
from typing import TypeAlias

from litestar import Request, Response
from litestar.exceptions import (
    ClientException,
    HTTPException,
    NotAuthorizedException,
    NotFoundException,
    PermissionDeniedException,
)
from litestar.exceptions.responses import create_exception_response
from litestar.status_codes import HTTP_400_BAD_REQUEST, HTTP_404_NOT_FOUND, HTTP_409_CONFLICT

from app.services.ad_exceptions import (
    AdGalleryConflictError,
    AdNotFoundError,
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

HttpExceptionFactory: TypeAlias = Callable[[Exception], HTTPException]


class ServiceExceptionMapper:
    def __init__(
        self,
        mapping: dict[type[Exception], HttpExceptionFactory] | None = None,
    ) -> None:
        self._mapping = (
            mapping
            if mapping is not None
            else {
                UserAlreadyExistsError: self._map_user_already_exists,
                InvalidEmailError: lambda _: ClientException(
                    "invalid email", status_code=HTTP_400_BAD_REQUEST
                ),
                InvalidDisplayNameError: self._map_invalid_display_name,
                InvalidCredentialsError: self._map_invalid_credentials,
                InvalidPasswordResetTokenError: self._map_invalid_password_reset_token,
                InvalidAdPriceError: self._map_invalid_ad_price,
                InvalidAdDataError: self._map_invalid_ad_data,
                InvalidAdImageError: self._map_invalid_ad_data,
                AdGalleryConflictError: lambda _: ClientException(
                    "ad gallery has changed", status_code=HTTP_409_CONFLICT
                ),
                AdNotFoundError: self._map_ad_not_found,
                PermissionDeniedError: self._map_permission_denied,
                CategoryNotFoundError: self._map_category_not_found,
                CategoryParentNotFoundError: self._map_category_parent_not_found,
                CategoryConflictError: self._map_category_conflict,
                InvalidCategoryHierarchyError: self._map_invalid_category_hierarchy,
                InvalidCategoryNameError: self._map_invalid_category_name,
                CommentAdNotFoundError: self._map_comment_ad_not_found,
                InvalidCommentContentError: self._map_invalid_comment_content,
            }
        )

    def to_http_exception(self, error: Exception) -> HTTPException | None:
        for error_type, factory in self._mapping.items():
            if isinstance(error, error_type):
                return factory(error)
        return None

    def _map_user_already_exists(self, _: Exception) -> HTTPException:
        return ClientException("user already exists", status_code=HTTP_409_CONFLICT)

    def _map_invalid_display_name(self, _: Exception) -> HTTPException:
        return ClientException("invalid display name", status_code=HTTP_400_BAD_REQUEST)

    def _map_invalid_credentials(self, _: Exception) -> HTTPException:
        return NotAuthorizedException("invalid credentials")

    def _map_invalid_password_reset_token(self, _: Exception) -> HTTPException:
        return ClientException(
            "invalid or expired password reset token",
            status_code=HTTP_400_BAD_REQUEST,
        )

    def _map_invalid_ad_price(self, _: Exception) -> HTTPException:
        return ClientException("invalid ad price", status_code=HTTP_400_BAD_REQUEST)

    def _map_invalid_ad_data(self, error: Exception) -> HTTPException:
        return ClientException(
            str(error) or "invalid ad data",
            status_code=HTTP_400_BAD_REQUEST,
        )

    def _map_ad_not_found(self, error: Exception) -> HTTPException:
        return NotFoundException(str(error) or "ad not found")

    def _map_permission_denied(self, error: Exception) -> HTTPException:
        return PermissionDeniedException(str(error) or "permission denied")

    def _map_category_not_found(self, _: Exception) -> HTTPException:
        return ClientException("category not found", status_code=HTTP_404_NOT_FOUND)

    def _map_category_parent_not_found(self, error: Exception) -> HTTPException:
        return NotFoundException(str(error) or "parent category not found")

    def _map_category_conflict(self, error: Exception) -> HTTPException:
        return ClientException(str(error), status_code=HTTP_409_CONFLICT)

    def _map_invalid_category_hierarchy(self, error: Exception) -> HTTPException:
        return ClientException(str(error), status_code=HTTP_400_BAD_REQUEST)

    def _map_invalid_category_name(self, error: Exception) -> HTTPException:
        return ClientException(str(error), status_code=HTTP_400_BAD_REQUEST)

    def _map_comment_ad_not_found(self, _: Exception) -> HTTPException:
        return NotFoundException("ad not found")

    def _map_invalid_comment_content(self, error: Exception) -> HTTPException:
        return ClientException(str(error), status_code=HTTP_400_BAD_REQUEST)


service_exception_mapper = ServiceExceptionMapper()


def handle_service_error(request: Request, error: ServiceError) -> Response:
    http_error = service_exception_mapper.to_http_exception(error)
    return create_exception_response(request, http_error or error)
