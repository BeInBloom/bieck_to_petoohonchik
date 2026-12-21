from unittest.mock import AsyncMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain import Actor, Category, UserRole
from app.domain.category import CategorySlug, parse_category_slug
from app.repositories.category_repository import CategoryRepositoryContract
from app.services.category_service import CategoryService, InvalidCategoryNameError
from app.services.exceptions import PermissionDeniedError

STAFF_ACTOR = Actor(user_id=1, role=UserRole.STAFF)


def make_service() -> tuple[CategoryService, AsyncMock, AsyncMock]:
    category_repository = AsyncMock(spec=CategoryRepositoryContract)
    db_session = AsyncMock(spec=AsyncSession)
    return CategoryService(category_repository, db_session), category_repository, db_session


@pytest.mark.asyncio
async def test_create_category_commits_unit_of_work_once() -> None:
    service, category_repository, db_session = make_service()
    category = Category(id=1, name="Dogs", slug="dogs")
    category_repository.create_category.return_value = category

    result = await service.create_category(
        actor=STAFF_ACTOR,
        name="  Dogs  ",
        slug=CategorySlug("dogs"),
        parent_id=None,
    )

    assert result is category
    category_repository.create_category.assert_awaited_once_with(
        name="Dogs",
        slug=CategorySlug("dogs"),
        parent_id=None,
    )
    db_session.commit.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_update_category_commits_unit_of_work_once() -> None:
    service, category_repository, db_session = make_service()
    category = Category(id=1, name="Dogs", slug="dogs")
    category_repository.get_category.return_value = category
    category_repository.update_category.return_value = category

    result = await service.update_category(
        "dogs",
        actor=STAFF_ACTOR,
        name="Canines",
        new_slug=CategorySlug("canines"),
        parent_id=None,
    )

    assert result is category
    db_session.commit.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_delete_category_commits_unit_of_work_once() -> None:
    service, category_repository, db_session = make_service()
    category_repository.get_category.return_value = Category(id=1, name="Dogs", slug="dogs")
    category_repository.has_children.return_value = False
    category_repository.has_ads.return_value = False

    assert await service.delete_category("dogs", actor=STAFF_ACTOR) is True
    db_session.commit.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_read_category_methods_do_not_commit() -> None:
    service, category_repository, db_session = make_service()
    category_repository.list_categories.return_value = []
    category_repository.get_category.return_value = None

    assert await service.list_categories() == []
    assert await service.get_category("missing") is None
    db_session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_missing_category_mutations_do_not_commit() -> None:
    service, category_repository, db_session = make_service()
    category_repository.get_category.return_value = None

    result = await service.update_category(
        "missing",
        actor=STAFF_ACTOR,
        name="Dogs",
        new_slug=CategorySlug("dogs"),
        parent_id=None,
    )
    assert result is None
    assert await service.delete_category("missing", actor=STAFF_ACTOR) is False
    db_session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_regular_actor_cannot_mutate_categories() -> None:
    service, category_repository, db_session = make_service()
    actor = Actor(user_id=2, role=UserRole.USER)

    with pytest.raises(PermissionDeniedError):
        await service.create_category(
            actor=actor,
            name="Dogs",
            slug=CategorySlug("dogs"),
            parent_id=None,
        )
    with pytest.raises(PermissionDeniedError):
        await service.update_category(
            "dogs",
            actor=actor,
            name="Dogs",
            new_slug=CategorySlug("dogs"),
            parent_id=None,
        )
    with pytest.raises(PermissionDeniedError):
        await service.delete_category("dogs", actor=actor)

    category_repository.lock_category_tree.assert_not_awaited()
    db_session.commit.assert_not_awaited()


@pytest.mark.parametrize("name", ["", "   ", "a" * 129])
@pytest.mark.asyncio
async def test_category_service_rejects_invalid_names_before_persistence(name: str) -> None:
    service, category_repository, db_session = make_service()

    with pytest.raises(InvalidCategoryNameError):
        await service.create_category(
            actor=STAFF_ACTOR,
            name=name,
            slug=CategorySlug("dogs"),
            parent_id=None,
        )

    category_repository.lock_category_tree.assert_not_awaited()
    category_repository.create_category.assert_not_awaited()
    db_session.commit.assert_not_awaited()


@pytest.mark.parametrize("slug", ["", "Dogs", " dogs ", "a_b", "a--b", "a" * 129])
def test_category_slug_parser_enforces_write_format(slug: str) -> None:
    with pytest.raises(ValueError):
        parse_category_slug(slug)


@pytest.mark.asyncio
async def test_category_service_revalidates_new_type_slug_at_runtime() -> None:
    service, category_repository, db_session = make_service()

    with pytest.raises(ValueError):
        await service.create_category(
            actor=STAFF_ACTOR,
            name="Dogs",
            slug=CategorySlug("Dogs"),
            parent_id=None,
        )

    category_repository.lock_category_tree.assert_not_awaited()
    category_repository.create_category.assert_not_awaited()
    db_session.commit.assert_not_awaited()
