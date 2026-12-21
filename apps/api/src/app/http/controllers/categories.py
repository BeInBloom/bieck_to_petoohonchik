from typing import Annotated

from litestar import Controller, Response, delete, get, post, put
from litestar.exceptions import NotFoundException
from litestar.params import Dependency
from litestar.status_codes import HTTP_200_OK, HTTP_201_CREATED, HTTP_204_NO_CONTENT

from app.domain import Actor
from app.http.schemas import CategoryRead
from app.http.schemas.category import CategoryWrite
from app.services.category_service import CategoryServiceContract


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
        required_actor: Annotated[Actor, Dependency(skip_validation=True)],
    ) -> CategoryRead:
        category = await category_service.create_category(
            actor=required_actor,
            name=data.name,
            slug=data.slug,
            parent_id=data.parent_id,
        )

        return CategoryRead.validate_value(category)

    @put("/{slug:str}", status_code=HTTP_200_OK)
    async def update_category(
        self,
        slug: str,
        data: CategoryWrite,
        category_service: Annotated[CategoryServiceContract, Dependency(skip_validation=True)],
        required_actor: Annotated[Actor, Dependency(skip_validation=True)],
    ) -> CategoryRead:
        category = await category_service.update_category(
            slug,
            actor=required_actor,
            name=data.name,
            new_slug=data.slug,
            parent_id=data.parent_id,
        )

        if category is None:
            raise NotFoundException("category not found")

        return CategoryRead.validate_value(category)

    @delete("/{slug:str}", status_code=HTTP_204_NO_CONTENT)
    async def delete_category(
        self,
        slug: str,
        category_service: Annotated[CategoryServiceContract, Dependency(skip_validation=True)],
        required_actor: Annotated[Actor, Dependency(skip_validation=True)],
    ) -> Response[None]:
        deleted = await category_service.delete_category(slug, actor=required_actor)

        if not deleted:
            raise NotFoundException("category not found")

        return Response(None, status_code=HTTP_204_NO_CONTENT)
