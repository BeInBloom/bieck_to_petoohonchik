from typing import Annotated

from litestar import Controller, Response, delete, get, post, put
from litestar.exceptions import NotFoundException, PermissionDeniedException
from litestar.params import Dependency
from litestar.status_codes import HTTP_200_OK, HTTP_201_CREATED, HTTP_204_NO_CONTENT

from app.domain import User, UserRole
from app.http.schemas import CategoryRead
from app.http.schemas.category import CategoryWrite
from app.http.service_exception_mapper import service_exception_mapper
from app.services.category_service import CategoryServiceContract, CategoryServiceError


def _require_staff(user: User) -> None:
    if user.role != UserRole.STAFF:
        raise PermissionDeniedException("staff access required")


class CategoriesController(Controller):
    path = "/categories"

    @get(status_code=HTTP_200_OK)
    async def list_categories(
        self,
        category_service: Annotated[CategoryServiceContract, Dependency(skip_validation=True)],
    ) -> list[CategoryRead]:
        categories = await category_service.list_categories()
        return CategoryRead.validate_list(categories)

    @get("/{slug:str}", status_code=HTTP_200_OK)
    async def get_category(
        self,
        slug: str,
        category_service: Annotated[CategoryServiceContract, Dependency(skip_validation=True)],
    ) -> CategoryRead:
        category = await category_service.get_category(slug)

        if category is None:
            raise NotFoundException("category not found")

        return CategoryRead.validate_value(category)

    @post(status_code=HTTP_201_CREATED)
    async def create_category(
        self,
        data: CategoryWrite,
        category_service: Annotated[CategoryServiceContract, Dependency(skip_validation=True)],
        required_current_user: Annotated[User, Dependency(skip_validation=True)],
    ) -> CategoryRead:
        _require_staff(required_current_user)

        try:
            category = await category_service.create_category(
                name=data.name,
                slug=data.slug,
                parent_id=data.parent_id,
            )
        except CategoryServiceError as error:
            service_exception_mapper.raise_http_exception(error)

        return CategoryRead.validate_value(category)

    @put("/{slug:str}", status_code=HTTP_200_OK)
    async def update_category(
        self,
        slug: str,
        data: CategoryWrite,
        category_service: Annotated[CategoryServiceContract, Dependency(skip_validation=True)],
        required_current_user: Annotated[User, Dependency(skip_validation=True)],
    ) -> CategoryRead:
        _require_staff(required_current_user)

        try:
            category = await category_service.update_category(
                slug,
                name=data.name,
                new_slug=data.slug,
                parent_id=data.parent_id,
            )
        except CategoryServiceError as error:
            service_exception_mapper.raise_http_exception(error)

        if category is None:
            raise NotFoundException("category not found")

        return CategoryRead.validate_value(category)

    @delete("/{slug:str}", status_code=HTTP_204_NO_CONTENT)
    async def delete_category(
        self,
        slug: str,
        category_service: Annotated[CategoryServiceContract, Dependency(skip_validation=True)],
        required_current_user: Annotated[User, Dependency(skip_validation=True)],
    ) -> Response[None]:
        _require_staff(required_current_user)

        try:
            deleted = await category_service.delete_category(slug)
        except CategoryServiceError as error:
            service_exception_mapper.raise_http_exception(error)

        if not deleted:
            raise NotFoundException("category not found")

        return Response(None, status_code=HTTP_204_NO_CONTENT)
