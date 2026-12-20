from unittest.mock import AsyncMock

import pytest

from app.domain import Ad
from app.repositories.ad_repository import AdRepositoryContract
from app.repositories.comment_repository import CommentRepositoryContract
from app.services.comment_service import CommentAdNotFoundError, CommentService


def _available_ad(id: int = 1) -> Ad:
    return Ad(
        id=id,
        title="Puppy",
        description="Healthy puppy",
        price_minor=100_000,
        category_id=1,
        owner_id=1,
    )


@pytest.mark.asyncio
async def test_public_list_checks_ad_availability_before_loading_comments() -> None:
    repository = AsyncMock(spec=CommentRepositoryContract)
    ad_reader = AsyncMock(spec=AdRepositoryContract)
    ad_reader.get_ad.return_value = _available_ad()
    service = CommentService(repository, ad_reader)

    await service.list_visible_comments(7)

    ad_reader.get_ad.assert_awaited_once_with(7, include_hidden=True)
    repository.list_visible_comments.assert_awaited_once_with(7)


@pytest.mark.asyncio
async def test_create_uses_authenticated_author_and_publishes_immediately() -> None:
    repository = AsyncMock(spec=CommentRepositoryContract)
    repository.create_comment.return_value = 19
    ad_reader = AsyncMock(spec=AdRepositoryContract)
    ad_reader.get_ad.return_value = _available_ad()
    service = CommentService(repository, ad_reader)

    created_id = await service.create_comment(ad_id=7, author_id=23, content="Is it available?")

    assert created_id == 19
    repository.create_comment.assert_awaited_once_with(
        ad_id=7,
        author_id=23,
        content="Is it available?",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["list", "create"])
async def test_unavailable_ad_is_not_found_and_does_not_touch_comments(operation: str) -> None:
    repository = AsyncMock(spec=CommentRepositoryContract)
    ad_reader = AsyncMock(spec=AdRepositoryContract)
    ad_reader.get_ad.return_value = None
    service = CommentService(repository, ad_reader)

    with pytest.raises(CommentAdNotFoundError):
        if operation == "list":
            await service.list_visible_comments(7)
        else:
            await service.create_comment(ad_id=7, author_id=23, content="Hello")

    ad_reader.get_ad.assert_awaited_once()
    repository.list_visible_comments.assert_not_awaited()
    repository.create_comment.assert_not_awaited()


@pytest.mark.asyncio
async def test_staff_list_returns_all_comments_without_public_ad_filtering() -> None:
    repository = AsyncMock(spec=CommentRepositoryContract)
    ad_reader = AsyncMock(spec=AdRepositoryContract)
    service = CommentService(repository, ad_reader)

    await service.list_all_comments()

    repository.list_all_comments.assert_awaited_once_with()
    ad_reader.get_ad.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("hidden", [True, False])
async def test_staff_can_hide_and_unhide_comments(hidden: bool) -> None:
    repository = AsyncMock(spec=CommentRepositoryContract)
    ad_reader = AsyncMock(spec=AdRepositoryContract)
    service = CommentService(repository, ad_reader)

    await service.set_comment_hidden(11, hidden)

    repository.set_comment_hidden.assert_awaited_once_with(11, hidden)
