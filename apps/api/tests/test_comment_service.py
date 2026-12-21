from unittest.mock import AsyncMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain import Actor, Ad, UserRole
from app.domain.comment import Comment
from app.repositories.ad_repository import AdRepositoryContract
from app.repositories.comment_repository import CommentRepositoryContract
from app.services.comment_service import (
    MAX_COMMENT_CONTENT_LENGTH,
    CommentAdNotFoundError,
    CommentService,
    InvalidCommentContentError,
)
from app.services.exceptions import PermissionDeniedError


def _available_ad(id: int = 1) -> Ad:
    return Ad(
        id=id,
        title="Puppy",
        description="Healthy puppy",
        price_minor=100_000,
        category_id=1,
        owner_id=1,
    )


def make_actor(role: UserRole = UserRole.USER) -> Actor:
    return Actor(user_id=23, role=role)


@pytest.mark.asyncio
async def test_public_list_checks_ad_availability_before_loading_comments() -> None:
    repository = AsyncMock(spec=CommentRepositoryContract)
    ad_reader = AsyncMock(spec=AdRepositoryContract)
    ad_reader.get_ad.return_value = _available_ad()
    db_session = AsyncMock(spec=AsyncSession)
    service = CommentService(repository, ad_reader, db_session)

    await service.list_visible_comments(7)

    ad_reader.get_ad.assert_awaited_once_with(7, include_hidden=True)
    repository.list_visible_comments.assert_awaited_once_with(7)
    db_session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_create_uses_authenticated_author_and_publishes_immediately() -> None:
    repository = AsyncMock(spec=CommentRepositoryContract)
    repository.create_comment.return_value = 19
    ad_reader = AsyncMock(spec=AdRepositoryContract)
    ad_reader.get_ad.return_value = _available_ad()
    db_session = AsyncMock(spec=AsyncSession)
    service = CommentService(repository, ad_reader, db_session)

    created_id = await service.create_comment(
        ad_id=7, actor=make_actor(), content="  Is it available?  "
    )

    assert created_id == 19
    repository.create_comment.assert_awaited_once_with(
        ad_id=7,
        author_id=23,
        content="Is it available?",
    )
    db_session.commit.assert_awaited_once_with()


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["list", "create"])
async def test_unavailable_ad_is_not_found_and_does_not_touch_comments(operation: str) -> None:
    repository = AsyncMock(spec=CommentRepositoryContract)
    ad_reader = AsyncMock(spec=AdRepositoryContract)
    ad_reader.get_ad.return_value = None
    db_session = AsyncMock(spec=AsyncSession)
    service = CommentService(repository, ad_reader, db_session)

    with pytest.raises(CommentAdNotFoundError):
        if operation == "list":
            await service.list_visible_comments(7)
        else:
            await service.create_comment(ad_id=7, actor=make_actor(), content="Hello")

    ad_reader.get_ad.assert_awaited_once()
    repository.list_visible_comments.assert_not_awaited()
    repository.create_comment.assert_not_awaited()
    db_session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_staff_list_returns_all_comments_without_public_ad_filtering() -> None:
    repository = AsyncMock(spec=CommentRepositoryContract)
    ad_reader = AsyncMock(spec=AdRepositoryContract)
    db_session = AsyncMock(spec=AsyncSession)
    service = CommentService(repository, ad_reader, db_session)

    await service.list_all_comments(actor=make_actor(UserRole.STAFF))

    repository.list_all_comments.assert_awaited_once_with()
    ad_reader.get_ad.assert_not_awaited()
    db_session.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("hidden", [True, False])
async def test_staff_can_hide_and_unhide_comments(hidden: bool) -> None:
    repository = AsyncMock(spec=CommentRepositoryContract)
    ad_reader = AsyncMock(spec=AdRepositoryContract)
    db_session = AsyncMock(spec=AsyncSession)
    comment = Comment(id=11, ad_id=7, author_id=23, content="Hello")
    repository.set_comment_hidden.return_value = comment
    service = CommentService(repository, ad_reader, db_session)

    result = await service.set_comment_hidden(11, hidden, actor=make_actor(UserRole.STAFF))

    assert result is comment
    repository.set_comment_hidden.assert_awaited_once_with(11, hidden)
    db_session.commit.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_missing_comment_moderation_does_not_commit() -> None:
    repository = AsyncMock(spec=CommentRepositoryContract)
    ad_reader = AsyncMock(spec=AdRepositoryContract)
    db_session = AsyncMock(spec=AsyncSession)
    repository.set_comment_hidden.return_value = None
    service = CommentService(repository, ad_reader, db_session)

    assert await service.set_comment_hidden(999, True, actor=make_actor(UserRole.STAFF)) is None
    db_session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_regular_actor_cannot_moderate_comments() -> None:
    repository = AsyncMock(spec=CommentRepositoryContract)
    ad_reader = AsyncMock(spec=AdRepositoryContract)
    db_session = AsyncMock(spec=AsyncSession)
    service = CommentService(repository, ad_reader, db_session)

    with pytest.raises(PermissionDeniedError):
        await service.list_all_comments(actor=make_actor())
    with pytest.raises(PermissionDeniedError):
        await service.set_comment_hidden(11, True, actor=make_actor())

    repository.list_all_comments.assert_not_awaited()
    repository.set_comment_hidden.assert_not_awaited()
    db_session.commit.assert_not_awaited()


@pytest.mark.parametrize("content", ["", "   ", "a" * (MAX_COMMENT_CONTENT_LENGTH + 1)])
@pytest.mark.asyncio
async def test_comment_service_rejects_invalid_content_before_persistence(content: str) -> None:
    repository = AsyncMock(spec=CommentRepositoryContract)
    ad_reader = AsyncMock(spec=AdRepositoryContract)
    db_session = AsyncMock(spec=AsyncSession)
    service = CommentService(repository, ad_reader, db_session)

    with pytest.raises(InvalidCommentContentError):
        await service.create_comment(ad_id=7, actor=make_actor(), content=content)

    ad_reader.get_ad.assert_not_awaited()
    repository.create_comment.assert_not_awaited()
    db_session.commit.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("deleted", [False, True])
async def test_staff_cannot_comment_on_hidden_or_deleted_ad(deleted: bool) -> None:
    repository = AsyncMock(spec=CommentRepositoryContract)
    reader = AsyncMock(spec=AdRepositoryContract)
    ad = _available_ad()
    ad.hide()
    if deleted:
        ad.delete()
    reader.get_ad.return_value = ad
    service = CommentService(repository, reader, AsyncMock(spec=AsyncSession))
    with pytest.raises(CommentAdNotFoundError):
        await service.create_comment(ad_id=ad.id, actor=make_actor(UserRole.STAFF), content="Hello")
    repository.create_comment.assert_not_awaited()
