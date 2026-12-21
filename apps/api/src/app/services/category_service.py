from abc import ABC, abstractmethod

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain import Actor, Category
from app.domain.category import CategorySlug, parse_category_slug
from app.repositories.category_repository import (
    CategoryDeleteConflictError,
    CategoryRepositoryContract,
    DuplicateCategorySlugError,
)
from app.services.authorization import require_staff
from app.services.exceptions import ServiceError


class CategoryServiceError(ServiceError):
    pass


class CategoryConflictError(CategoryServiceError):
    pass


class CategoryParentNotFoundError(CategoryServiceError):
    pass


class InvalidCategoryHierarchyError(CategoryServiceError):
    pass


class InvalidCategoryNameError(CategoryServiceError, ValueError):
    pass


MAX_CATEGORY_NAME_LENGTH = 128


def _normalize_category_name(name: str) -> str:
    normalized = name.strip()
    if not normalized:
        raise InvalidCategoryNameError("category name must not be blank")
    if len(normalized) > MAX_CATEGORY_NAME_LENGTH:
        raise InvalidCategoryNameError("category name must contain at most 128 characters")
    return normalized


class CategoryServiceContract(ABC):
    @abstractmethod
    async def list_categories(self) -> list[Category]: ...

    @abstractmethod
    async def get_category(self, slug: str) -> Category | None: ...

    @abstractmethod
    async def create_category(
        self,
        *,
        actor: Actor,
        name: str,
        slug: CategorySlug,
        parent_id: int | None,
    ) -> Category: ...

    @abstractmethod
    async def update_category(
        self,
        slug: str,
        *,
        actor: Actor,
        name: str,
        new_slug: CategorySlug,
        parent_id: int | None,
    ) -> Category | None: ...

    @abstractmethod
    async def delete_category(self, slug: str, *, actor: Actor) -> bool: ...


class CategoryService(CategoryServiceContract):
    def __init__(self, category_repo: CategoryRepositoryContract, db_session: AsyncSession) -> None:
        self._category_repo = category_repo
        self._db_session = db_session

    async def list_categories(self) -> list[Category]:
        return await self._category_repo.list_categories()

    async def get_category(self, slug: str) -> Category | None:
        return await self._category_repo.get_category(slug)

    async def create_category(
        self,
        *,
        actor: Actor,
        name: str,
        slug: CategorySlug,
        parent_id: int | None,
    ) -> Category:
        require_staff(actor)
        normalized_name = _normalize_category_name(name)
        normalized_slug = parse_category_slug(slug)
        await self._category_repo.lock_category_tree()
        await self._validate_parent(parent_id)

        try:
            category = await self._category_repo.create_category(
                name=normalized_name,
                slug=normalized_slug,
                parent_id=parent_id,
            )
        except DuplicateCategorySlugError as error:
            raise CategoryConflictError("category slug already exists") from error
        await self._db_session.commit()
        return category

    async def update_category(
        self,
        slug: str,
        *,
        actor: Actor,
        name: str,
        new_slug: CategorySlug,
        parent_id: int | None,
    ) -> Category | None:
        require_staff(actor)
        normalized_name = _normalize_category_name(name)
        normalized_new_slug = parse_category_slug(new_slug)
        await self._category_repo.lock_category_tree()
        category = await self._category_repo.get_category(slug)
        if category is None:
            return None

        await self._validate_parent(parent_id, category_id=category.id)

        if parent_id is not None and await self._category_repo.has_children(category.id):
            raise InvalidCategoryHierarchyError("categories support at most two levels")

        try:
            category = await self._category_repo.update_category(
                category,
                name=normalized_name,
                slug=normalized_new_slug,
                parent_id=parent_id,
            )
        except DuplicateCategorySlugError as error:
            raise CategoryConflictError("category slug already exists") from error
        await self._db_session.commit()
        return category

    async def delete_category(self, slug: str, *, actor: Actor) -> bool:
        require_staff(actor)
        await self._category_repo.lock_category_tree()
        category = await self._category_repo.get_category(slug)
        if category is None:
            return False

        if await self._category_repo.has_children(category.id):
            raise CategoryConflictError("cannot delete category with children")

        if await self._category_repo.has_ads(category.id):
            raise CategoryConflictError("cannot delete category with ads")

        try:
            await self._category_repo.delete_category(category)
        except CategoryDeleteConflictError as error:
            raise CategoryConflictError("cannot delete category with children or ads") from error
        await self._db_session.commit()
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
