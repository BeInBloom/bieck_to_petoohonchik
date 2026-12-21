import asyncio
from abc import ABC, abstractmethod
from collections.abc import Callable

from sqlalchemy import event, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased
from sqlalchemy.util.concurrency import await_only

from app.domain import Ad, Category
from app.domain.ad import AdImage


class AdRepositoryContract(ABC):
    @abstractmethod
    async def get_ad(
        self,
        id: int,
        *,
        include_hidden: bool = False,
        include_deleted: bool = False,
        for_update: bool = False,
        owner_id: int | None = None,
    ) -> Ad | None: ...

    @abstractmethod
    async def list_ads(
        self,
        limit: int,
        offset: int,
        *,
        search: str | None = None,
        category_id: int | None = None,
        owner_id: int | None = None,
        include_hidden: bool = False,
        include_deleted: bool = False,
    ) -> tuple[list[Ad], int]: ...

    @abstractmethod
    async def create_ad(
        self,
        *,
        title: str,
        description: str,
        contacts: str,
        price_minor: int,
        category_id: int,
        owner_id: int,
    ) -> int: ...

    @abstractmethod
    async def save_ad(self, ad: Ad) -> None: ...

    @abstractmethod
    async def get_image(self, *, ad_id: int, image_id: int) -> AdImage | None: ...

    @abstractmethod
    async def list_images(self, ad_id: int) -> list[AdImage]: ...

    @abstractmethod
    async def save_image_order(self, images: list[AdImage]) -> None: ...

    @abstractmethod
    async def add_image(
        self,
        *,
        ad_id: int,
        storage_key: str,
        original_filename: str,
        content_type: str,
        size_bytes: int,
        position: int,
    ) -> AdImage: ...

    @abstractmethod
    async def delete_images(self, images: list[AdImage]) -> None: ...

    @abstractmethod
    def register_transaction_cleanup(
        self,
        *,
        after_commit: Callable[[], None],
        after_rollback: Callable[[], None],
    ) -> None: ...


class AdRepository(AdRepositoryContract):
    def __init__(self, db_session: AsyncSession) -> None:
        self._db_session = db_session

    async def get_ad(
        self,
        id: int,
        *,
        include_hidden: bool = False,
        include_deleted: bool = False,
        for_update: bool = False,
        owner_id: int | None = None,
    ) -> Ad | None:
        conditions = [Ad.id == id]
        if owner_id is not None:
            conditions.append(Ad.owner_id == owner_id)
        if not include_hidden:
            conditions.append(Ad.hidden_at.is_(None))
        if not include_deleted:
            conditions.append(Ad.deleted_at.is_(None))

        statement = select(Ad).where(*conditions)
        if for_update:
            statement = statement.with_for_update().execution_options(populate_existing=True)
        result = await self._db_session.execute(statement)
        return result.scalar_one_or_none()

    async def list_ads(
        self,
        limit: int,
        offset: int,
        *,
        search: str | None = None,
        category_id: int | None = None,
        owner_id: int | None = None,
        include_hidden: bool = False,
        include_deleted: bool = False,
    ) -> tuple[list[Ad], int]:
        conditions = []
        if not include_hidden:
            conditions.append(Ad.hidden_at.is_(None))
        if not include_deleted:
            conditions.append(Ad.deleted_at.is_(None))
        if owner_id is not None:
            conditions.append(Ad.owner_id == owner_id)
        if search:
            escaped_search = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped_search}%"
            conditions.append(
                (Ad.title.ilike(pattern, escape="\\"))
                | (Ad.description.ilike(pattern, escape="\\"))
            )
        if category_id is not None:
            category_tree = (
                select(Category.id)
                .where(Category.id == category_id)
                .cte("ad_category_tree", recursive=True)
            )
            child_category = aliased(Category)
            category_tree = category_tree.union(
                select(child_category.id).where(child_category.parent_id == category_tree.c.id)
            )
            conditions.append(Ad.category_id.in_(select(category_tree.c.id)))

        total_stmt = select(func.count(Ad.id)).where(*conditions)
        total_result = await self._db_session.execute(total_stmt)
        total = total_result.scalar_one()

        items_stmt = (
            select(Ad)
            .where(*conditions)
            .order_by(Ad.created_at.desc(), Ad.id.desc())
            .limit(limit)
            .offset(offset)
        )
        items_result = await self._db_session.execute(items_stmt)
        return list(items_result.scalars().unique().all()), total

    async def create_ad(
        self,
        *,
        title: str,
        description: str,
        contacts: str,
        price_minor: int,
        category_id: int,
        owner_id: int,
    ) -> int:
        ad = Ad(
            title=title,
            description=description,
            contacts=contacts,
            price_minor=price_minor,
            category_id=category_id,
            owner_id=owner_id,
        )
        self._db_session.add(ad)
        await self._db_session.flush()
        return ad.id

    async def save_ad(self, ad: Ad) -> None:
        await self._db_session.flush()
        await self._db_session.refresh(ad, attribute_names=["updated_at"])

    async def get_image(self, *, ad_id: int, image_id: int) -> AdImage | None:
        result = await self._db_session.execute(
            select(AdImage).where(AdImage.ad_id == ad_id, AdImage.id == image_id)
        )
        return result.scalar_one_or_none()

    async def list_images(self, ad_id: int) -> list[AdImage]:
        result = await self._db_session.execute(
            select(AdImage).where(AdImage.ad_id == ad_id).order_by(AdImage.position, AdImage.id)
        )
        return list(result.scalars().all())

    async def save_image_order(self, images: list[AdImage]) -> None:
        for position, image in enumerate(images):
            image.position = position
        await self._db_session.flush()

    async def add_image(
        self,
        *,
        ad_id: int,
        storage_key: str,
        original_filename: str,
        content_type: str,
        size_bytes: int,
        position: int,
    ) -> AdImage:
        image = AdImage(
            ad_id=ad_id,
            storage_key=storage_key,
            original_filename=original_filename,
            content_type=content_type,
            size_bytes=size_bytes,
            position=position,
        )
        self._db_session.add(image)
        await self._db_session.flush()
        return image

    async def delete_images(self, images: list[AdImage]) -> None:
        for image in images:
            await self._db_session.delete(image)
        await self._db_session.flush()

    def register_transaction_cleanup(
        self,
        *,
        after_commit: Callable[[], None],
        after_rollback: Callable[[], None],
    ) -> None:
        session = self._db_session.sync_session

        def commit_listener(_: object) -> None:
            event.remove(session, "after_rollback", rollback_listener)
            await_only(asyncio.to_thread(after_commit))

        def rollback_listener(_: object) -> None:
            event.remove(session, "after_commit", commit_listener)
            await_only(asyncio.to_thread(after_rollback))

        event.listen(session, "after_commit", commit_listener, once=True)
        event.listen(session, "after_rollback", rollback_listener, once=True)
