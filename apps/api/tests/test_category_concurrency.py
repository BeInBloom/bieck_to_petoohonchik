import asyncio
from collections.abc import Awaitable, Callable

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain import Actor, Ad, Category, User, UserRole
from app.domain.category import CategorySlug
from app.repositories.ad_repository import AdRepository
from app.repositories.category_repository import CategoryRepository
from app.services.ad_image_storage import LocalAdImageStorage
from app.services.ad_service import AdService
from app.services.category_service import (
    CategoryConflictError,
    CategoryParentNotFoundError,
    CategoryService,
    CategoryServiceError,
    InvalidCategoryHierarchyError,
)
from app.services.exceptions import CategoryNotFoundError
from app.services.models import AdChanges, AdGalleryChanges, CreateAdCommand

STAFF_ACTOR = Actor(user_id=1, role=UserRole.STAFF)


class BarrierCategoryRepository(CategoryRepository):
    def __init__(self, session: AsyncSession, barrier: asyncio.Barrier) -> None:
        super().__init__(session)
        self._barrier = barrier

    async def lock_category_tree(self) -> None:
        await self._barrier.wait()
        await super().lock_category_tree()


async def _seed_categories(
    db_session_factory: async_sessionmaker[AsyncSession],
    *categories: Category,
) -> dict[str, int]:
    async with db_session_factory.begin() as session:
        session.add_all(categories)
        await session.flush()
        return {category.slug: category.id for category in categories}


async def _run_category_operation(
    db_session_factory: async_sessionmaker[AsyncSession],
    barrier: asyncio.Barrier,
    operation: Callable[[CategoryService], Awaitable[Category | bool | None]],
) -> Category | bool | None | CategoryServiceError:
    async with db_session_factory() as session:
        service = CategoryService(BarrierCategoryRepository(session, barrier), session)
        try:
            result = await operation(service)
        except CategoryServiceError as error:
            await session.rollback()
            return error
        return result


@pytest.mark.asyncio
async def test_concurrent_opposite_parent_moves_cannot_create_a_cycle(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    category_ids = await _seed_categories(
        db_session_factory,
        Category(name="A", slug="a"),
        Category(name="B", slug="b"),
    )
    barrier = asyncio.Barrier(2)

    async def move_a(service: CategoryService) -> Category | None:
        return await service.update_category(
            "a",
            actor=STAFF_ACTOR,
            name="A",
            new_slug=CategorySlug("a"),
            parent_id=category_ids["b"],
        )

    async def move_b(service: CategoryService) -> Category | None:
        return await service.update_category(
            "b",
            actor=STAFF_ACTOR,
            name="B",
            new_slug=CategorySlug("b"),
            parent_id=category_ids["a"],
        )

    async with asyncio.timeout(10):
        results = await asyncio.gather(
            _run_category_operation(db_session_factory, barrier, move_a),
            _run_category_operation(db_session_factory, barrier, move_b),
        )

    assert sum(isinstance(result, Category) for result in results) == 1
    assert sum(isinstance(result, InvalidCategoryHierarchyError) for result in results) == 1

    async with db_session_factory() as session:
        categories = {
            category.slug: category for category in (await session.scalars(select(Category))).all()
        }
    category_a = categories["a"]
    category_b = categories["b"]
    assert (category_a.parent_id is None) != (category_b.parent_id is None)
    root = category_a if category_a.parent_id is None else category_b
    child = category_b if category_a.parent_id is None else category_a
    assert child.parent_id == root.id


@pytest.mark.asyncio
async def test_move_parent_and_add_child_race_preserves_two_level_tree(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    category_ids = await _seed_categories(
        db_session_factory,
        Category(name="A", slug="a"),
        Category(name="B", slug="b"),
    )
    barrier = asyncio.Barrier(2)

    async def move_a(service: CategoryService) -> Category | None:
        return await service.update_category(
            "a",
            actor=STAFF_ACTOR,
            name="A",
            new_slug=CategorySlug("a"),
            parent_id=category_ids["b"],
        )

    async def add_child(service: CategoryService) -> Category:
        return await service.create_category(
            actor=STAFF_ACTOR,
            name="Child",
            slug=CategorySlug("child"),
            parent_id=category_ids["a"],
        )

    async with asyncio.timeout(10):
        results = await asyncio.gather(
            _run_category_operation(db_session_factory, barrier, move_a),
            _run_category_operation(db_session_factory, barrier, add_child),
        )

    assert sum(isinstance(result, Category) for result in results) == 1
    assert sum(isinstance(result, InvalidCategoryHierarchyError) for result in results) == 1

    async with db_session_factory() as session:
        categories = {
            category.slug: category for category in (await session.scalars(select(Category))).all()
        }
    category_a = categories["a"]
    category_b = categories["b"]
    child = categories.get("child")
    if category_a.parent_id is None:
        assert category_b.parent_id is None
        assert child is not None
        assert child.parent_id == category_a.id
    else:
        assert category_a.parent_id == category_b.id
        assert category_b.parent_id is None
        assert child is None


@pytest.mark.asyncio
async def test_delete_and_add_child_race_leaves_parent_and_child_consistent(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    category_ids = await _seed_categories(
        db_session_factory,
        Category(name="Parent", slug="parent"),
    )
    barrier = asyncio.Barrier(2)

    async def delete_parent(service: CategoryService) -> bool:
        return await service.delete_category("parent", actor=STAFF_ACTOR)

    async def add_child(service: CategoryService) -> Category:
        return await service.create_category(
            actor=STAFF_ACTOR,
            name="Child",
            slug=CategorySlug("child"),
            parent_id=category_ids["parent"],
        )

    async with asyncio.timeout(10):
        delete_result, add_result = await asyncio.gather(
            _run_category_operation(db_session_factory, barrier, delete_parent),
            _run_category_operation(db_session_factory, barrier, add_child),
        )

    async with db_session_factory() as session:
        categories = {
            category.slug: category for category in (await session.scalars(select(Category))).all()
        }
    if delete_result is True:
        assert isinstance(add_result, CategoryParentNotFoundError)
        assert categories == {}
    else:
        assert isinstance(delete_result, CategoryConflictError)
        assert isinstance(add_result, Category)
        assert categories["child"].parent_id == categories["parent"].id


@pytest.mark.asyncio
async def test_delete_and_create_ad_race_returns_conflict_and_preserves_both_rows(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    category_ids = await _seed_categories(
        db_session_factory,
        Category(name="Dogs", slug="dogs"),
    )
    async with db_session_factory.begin() as session:
        owner = User(
            email="owner@example.com",
            display_name="Owner",
            password_hash="hashed-password",
        )
        session.add(owner)
        await session.flush()
        owner_id = owner.id

    ads_checked = asyncio.Event()
    resume_delete = asyncio.Event()

    class PauseAfterAdCheckCategoryRepository(CategoryRepository):
        async def has_ads(self, category_id: int) -> bool:
            has_ads = await super().has_ads(category_id)
            ads_checked.set()
            await resume_delete.wait()
            return has_ads

    async def delete_category() -> bool | CategoryServiceError:
        async with db_session_factory() as session:
            service = CategoryService(PauseAfterAdCheckCategoryRepository(session), session)
            try:
                result = await service.delete_category("dogs", actor=STAFF_ACTOR)
            except CategoryServiceError as error:
                await session.rollback()
                return error
            return result

    async with asyncio.timeout(10):
        delete_task = asyncio.create_task(delete_category())
        await ads_checked.wait()
        try:
            async with db_session_factory.begin() as session:
                await AdRepository(session).create_ad(
                    title="Puppy",
                    description="Healthy puppy",
                    contacts="@owner",
                    price_minor=150_000,
                    category_id=category_ids["dogs"],
                    owner_id=owner_id,
                )
        finally:
            resume_delete.set()
        delete_result = await delete_task

    assert isinstance(delete_result, CategoryConflictError)
    assert str(delete_result) == "cannot delete category with children or ads"
    async with db_session_factory() as session:
        category = await session.get(Category, category_ids["dogs"])
        ad = await session.scalar(select(Ad))
    assert category is not None
    assert ad is not None
    assert ad.category_id == category.id


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["create", "patch", "put"])
@pytest.mark.parametrize("first", ["delete", "save", "rollback"])
async def test_category_deletion_serializes_with_ad_writes(
    db_session_factory: async_sessionmaker[AsyncSession], tmp_path, operation: str, first: str
) -> None:
    ids = await _seed_categories(
        db_session_factory, Category(name="Dogs", slug="dogs"), Category(name="Cats", slug="cats")
    )
    async with db_session_factory.begin() as session:
        owner = User(email="owner@example.com", display_name="Owner", password_hash="hash")
        session.add(owner)
        await session.flush()
        actor = Actor(user_id=owner.id, role=UserRole.USER)
        ad_id = None
        if operation != "create":
            ad_id = await AdRepository(session).create_ad(
                title="Pet",
                description="Healthy",
                contacts="@owner",
                price_minor=0,
                category_id=ids["cats"],
                owner_id=owner.id,
            )

    locked = asyncio.Event()
    release = asyncio.Event()

    class CancelSave(Exception):
        pass

    class PausingRepository(CategoryRepository):
        async def get_category_for_ad(self, category_id: int) -> Category | None:
            category = await super().get_category_for_ad(category_id)
            if first != "delete":
                locked.set()
                await release.wait()
                if first == "rollback":
                    raise CancelSave
            return category

        async def delete_category(self, category: Category) -> None:
            await super().delete_category(category)
            if first == "delete":
                locked.set()
                await release.wait()

    async def save(session: AsyncSession) -> None:
        service = AdService(
            AdRepository(session),
            PausingRepository(session),
            LocalAdImageStorage(tmp_path),
            session,
        )
        try:
            if ad_id is None:
                command = CreateAdCommand("Pet", "Healthy", "@owner", 0, ids["dogs"])
                await service.create_ad(command, actor=actor)
            elif operation == "patch":
                await service.update_ad(ad_id, actor, AdChanges(category_id=ids["dogs"]))
            else:
                await service.edit_ad(
                    ad_id,
                    actor,
                    AdChanges(category_id=ids["dogs"]),
                    AdGalleryChanges((), (), ()),
                    [],
                )
        except CancelSave:
            await session.rollback()

    async def delete(session: AsyncSession) -> None:
        service = CategoryService(PausingRepository(session), session)
        assert await service.delete_category("dogs", actor=STAFF_ACTOR)

    leader, follower = (delete, save) if first == "delete" else (save, delete)
    async with asyncio.timeout(10), db_session_factory() as a, db_session_factory() as b:
        leader_pid = await a.scalar(select(func.pg_backend_pid()))
        follower_pid = await b.scalar(select(func.pg_backend_pid()))
        leading = asyncio.create_task(leader(a))
        await locked.wait()
        waiting = asyncio.create_task(follower(b))
        try:
            # Release only once PostgreSQL confirms the second transaction is blocked.
            async with db_session_factory() as observer:
                blockers = select(func.pg_blocking_pids(follower_pid))
                while leader_pid not in (await observer.execute(blockers)).scalar_one():
                    assert not waiting.done()
        finally:
            release.set()
        await leading
        if first == "delete":
            with pytest.raises(CategoryNotFoundError):
                await waiting
        elif first == "save":
            with pytest.raises(CategoryConflictError):
                await waiting
        else:
            await waiting

    async with db_session_factory() as session:
        assert (await session.get(Category, ids["dogs"]) is not None) == (first == "save")
        original = None if operation == "create" else ids["cats"]
        assert await session.scalar(select(Ad.category_id)) == (
            ids["dogs"] if first == "save" else original
        )
