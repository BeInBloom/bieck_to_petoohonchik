from abc import ABC, abstractmethod

from sqlalchemy import column, exists, func, select, table
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain import Category
from app.domain.category import CategorySlug

_AD_TABLE = table("ad", column("category_id"))
_CATEGORY_TREE_LOCK_KEY = 0x6C69746573746172


class DuplicateCategorySlugError(Exception):
    pass


class CategoryDeleteConflictError(Exception):
    pass


class CategoryRepositoryContract(ABC):
    @abstractmethod
    async def lock_category_tree(self) -> None: ...

    @abstractmethod
    async def list_categories(self) -> list[Category]: ...

    @abstractmethod
    async def get_category(self, slug: str) -> Category | None: ...

    @abstractmethod
    async def get_category_by_id(self, id: int) -> Category | None: ...

    @abstractmethod
    async def get_category_for_ad(self, category_id: int) -> Category | None: ...

    @abstractmethod
    async def create_category(
        self,
        *,
        name: str,
        slug: CategorySlug,
        parent_id: int | None,
    ) -> Category: ...

    @abstractmethod
    async def update_category(
        self,
        category: Category,
        *,
        name: str,
        slug: CategorySlug,
        parent_id: int | None,
    ) -> Category: ...

    @abstractmethod
    async def delete_category(self, category: Category) -> None: ...

    @abstractmethod
    async def has_children(self, category_id: int) -> bool: ...

    @abstractmethod
    async def has_ads(self, category_id: int) -> bool: ...


class CategoryRepository(CategoryRepositoryContract):
    def __init__(self, db_session: AsyncSession) -> None:
        self._db_session = db_session

    async def lock_category_tree(self) -> None:
        await self._db_session.execute(select(func.pg_advisory_xact_lock(_CATEGORY_TREE_LOCK_KEY)))

    async def list_categories(self) -> list[Category]:
        stmt = select(Category).order_by(Category.name)
        result = await self._db_session.execute(stmt)
        return list(result.scalars().all())

    async def get_category(self, slug: str) -> Category | None:
        stmt = select(Category).where(Category.slug == slug)
        result = await self._db_session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_category_by_id(self, id: int) -> Category | None:
        stmt = select(Category).where(Category.id == id)
        result = await self._db_session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_category_for_ad(self, category_id: int) -> Category | None:
        stmt = (
            select(Category)
            .where(Category.id == category_id)
            .with_for_update(read=True, key_share=True)
        )
        return await self._db_session.scalar(stmt)

    async def create_category(
        self,
        *,
        name: str,
        slug: CategorySlug,
        parent_id: int | None,
    ) -> Category:
        category = Category(name=name, slug=slug, parent_id=parent_id)
        self._db_session.add(category)
        await self._flush()
        return category

    async def update_category(
        self,
        category: Category,
        *,
        name: str,
        slug: CategorySlug,
        parent_id: int | None,
    ) -> Category:
        category.name = name
        category.slug = slug
        category.parent_id = parent_id
        await self._flush()
        return category

    async def delete_category(self, category: Category) -> None:
        try:
            await self._db_session.delete(category)
            await self._db_session.flush()
        except IntegrityError as error:
            if getattr(error.orig, "sqlstate", None) == "23503":
                raise CategoryDeleteConflictError() from error
            raise

    async def has_children(self, category_id: int) -> bool:
        stmt = select(exists().where(Category.parent_id == category_id))
        result = await self._db_session.execute(stmt)
        return result.scalar_one()

    async def has_ads(self, category_id: int) -> bool:
        stmt = select(exists().where(_AD_TABLE.c.category_id == category_id))
        result = await self._db_session.execute(stmt)
        return result.scalar_one()

    async def _flush(self) -> None:
        try:
            await self._db_session.flush()
        except IntegrityError as error:
            if (
                getattr(error.orig, "sqlstate", None) == "23505"
                and getattr(getattr(error.orig, "diag", None), "constraint_name", None)
                == "ix_category_slug"
            ):
                raise DuplicateCategorySlugError() from error
            raise
