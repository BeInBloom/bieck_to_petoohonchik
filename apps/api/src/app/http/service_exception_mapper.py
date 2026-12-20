from collections.abc import Callable
from typing import Never, TypeAlias

from litestar.exceptions import (
    ClientException,
    HTTPException,
    NotAuthorizedException,
    NotFoundException,
    PermissionDeniedException,
)
from litestar.status_codes import HTTP_400_BAD_REQUEST, HTTP_404_NOT_FOUND, HTTP_409_CONFLICT

from app.services.ad_exceptions import (
    AdGalleryConflictError,
    AdNotFoundError,
    AdPermissionDeniedError,
    InvalidAdContactsError,
    InvalidAdImageError,
)
from app.services.category_service import (
    CategoryConflictError,
    CategoryParentNotFoundError,
    InvalidCategoryHierarchyError,
)
from app.services.comment_service import CommentAdNotFoundError
from app.services.exceptions import (
    CategoryNotFoundError,
    InvalidAdPriceError,
    InvalidCredentialsError,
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
                InvalidCredentialsError: self._map_invalid_credentials,
                InvalidPasswordResetTokenError: self._map_invalid_password_reset_token,
                InvalidAdPriceError: self._map_invalid_ad_price,
                InvalidAdContactsError: self._map_invalid_ad_data,
                InvalidAdImageError: self._map_invalid_ad_data,
                AdGalleryConflictError: lambda _: ClientException(
                    "ad gallery has changed", status_code=HTTP_409_CONFLICT
                ),
                AdNotFoundError: self._map_ad_not_found,
                AdPermissionDeniedError: self._map_ad_permission_denied,
                CategoryNotFoundError: self._map_category_not_found,
                CategoryParentNotFoundError: self._map_category_parent_not_found,
                CategoryConflictError: self._map_category_conflict,
                InvalidCategoryHierarchyError: self._map_invalid_category_hierarchy,
                CommentAdNotFoundError: self._map_comment_ad_not_found,
            }
        )

    def raise_http_exception(self, error: Exception) -> Never:
        for error_type, factory in self._mapping.items():
            if isinstance(error, error_type):
                raise factory(error) from error

        raise error

    def _map_user_already_exists(self, _: Exception) -> HTTPException:
        return ClientException("user already exists", status_code=HTTP_409_CONFLICT)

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

    def _map_ad_permission_denied(self, _: Exception) -> HTTPException:
        return PermissionDeniedException("permission denied")

    def _map_category_not_found(self, _: Exception) -> HTTPException:
        return ClientException("category not found", status_code=HTTP_404_NOT_FOUND)

    def _map_category_parent_not_found(self, error: Exception) -> HTTPException:
        return NotFoundException(str(error) or "parent category not found")

    def _map_category_conflict(self, error: Exception) -> HTTPException:
        return ClientException(str(error), status_code=HTTP_409_CONFLICT)

    def _map_invalid_category_hierarchy(self, error: Exception) -> HTTPException:
        return ClientException(str(error), status_code=HTTP_400_BAD_REQUEST)

    def _map_comment_ad_not_found(self, _: Exception) -> HTTPException:
        return NotFoundException("ad not found")


service_exception_mapper = ServiceExceptionMapper()
