from abc import ABC, abstractmethod

from app.domain import Category
from app.repositories.category_repository import (
    CategoryRepositoryContract,
    DuplicateCategorySlugError,
)


class CategoryServiceError(Exception):
    pass


class CategoryConflictError(CategoryServiceError):
    pass


class CategoryParentNotFoundError(CategoryServiceError):
    pass


class InvalidCategoryHierarchyError(CategoryServiceError):
    pass


class CategoryServiceContract(ABC):
    @abstractmethod
    async def list_categories(self) -> list[Category]: ...

    @abstractmethod
    async def get_category(self, slug: str) -> Category | None: ...

    @abstractmethod
    async def create_category(
        self,
        *,
        name: str,
        slug: str,
        parent_id: int | None,
    ) -> Category: ...

    @abstractmethod
    async def update_category(
        self,
        slug: str,
        *,
        name: str,
        new_slug: str,
        parent_id: int | None,
    ) -> Category | None: ...

    @abstractmethod
    async def delete_category(self, slug: str) -> bool: ...


class CategoryService(CategoryServiceContract):
    def __init__(self, category_repo: CategoryRepositoryContract) -> None:
        self._category_repo = category_repo

    async def list_categories(self) -> list[Category]:
        return await self._category_repo.list_categories()

    async def get_category(self, slug: str) -> Category | None:
        return await self._category_repo.get_category(slug)

    async def create_category(
        self,
        *,
        name: str,
        slug: str,
        parent_id: int | None,
    ) -> Category:
        await self._validate_parent(parent_id)

        try:
            return await self._category_repo.create_category(
                name=name,
                slug=slug,
                parent_id=parent_id,
            )
        except DuplicateCategorySlugError as error:
            raise CategoryConflictError("category slug already exists") from error

    async def update_category(
        self,
        slug: str,
        *,
        name: str,
        new_slug: str,
        parent_id: int | None,
    ) -> Category | None:
        category = await self._category_repo.get_category(slug)
        if category is None:
            return None

        await self._validate_parent(parent_id, category_id=category.id)

        if parent_id is not None and await self._category_repo.has_children(category.id):
            raise InvalidCategoryHierarchyError("categories support at most two levels")

        try:
            return await self._category_repo.update_category(
                category,
                name=name,
                slug=new_slug,
                parent_id=parent_id,
            )
        except DuplicateCategorySlugError as error:
            raise CategoryConflictError("category slug already exists") from error

    async def delete_category(self, slug: str) -> bool:
        category = await self._category_repo.get_category(slug)
        if category is None:
            return False

        if await self._category_repo.has_children(category.id):
            raise CategoryConflictError("cannot delete category with children")

        if await self._category_repo.has_ads(category.id):
            raise CategoryConflictError("cannot delete category with ads")

        await self._category_repo.delete_category(category)
        return True

    async def _validate_parent(
        self,
        parent_id: int | None,
        *,
        category_id: int | None = None,
    ) -> None:
        if parent_id is None:
            return

        if parent_id == category_id:
            raise InvalidCategoryHierarchyError("category cannot be its own parent")

        parent = await self._category_repo.get_category_by_id(parent_id)
        if parent is None:
            raise CategoryParentNotFoundError("parent category not found")

        if category_id is not None and parent.parent_id == category_id:
            raise InvalidCategoryHierarchyError("category parent would create a cycle")

        if parent.parent_id is not None:
            raise InvalidCategoryHierarchyError("categories support at most two levels")
