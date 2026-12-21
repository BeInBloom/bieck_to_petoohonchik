from abc import ABC, abstractmethod

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain import Actor
from app.domain.comment import Comment
from app.repositories.ad_repository import AdRepositoryContract
from app.repositories.comment_repository import CommentRepositoryContract
from app.services.authorization import require_staff
from app.services.exceptions import ServiceError


class CommentAdNotFoundError(ServiceError):
    pass


class InvalidCommentContentError(ServiceError, ValueError):
    pass


MAX_COMMENT_CONTENT_LENGTH = 5000


def _normalize_comment_content(content: str) -> str:
    normalized = content.strip()
    if not normalized:
        raise InvalidCommentContentError("comment content must not be blank")
    if len(normalized) > MAX_COMMENT_CONTENT_LENGTH:
        raise InvalidCommentContentError("comment content must contain at most 5000 characters")
    return normalized


class CommentServiceContract(ABC):
    @abstractmethod
    async def list_visible_comments(
        self, ad_id: int, viewer: Actor | None = None
    ) -> list[Comment]: ...

    @abstractmethod
    async def create_comment(self, *, ad_id: int, actor: Actor, content: str) -> int: ...

    @abstractmethod
    async def list_all_comments(self, *, actor: Actor) -> list[Comment]: ...

    @abstractmethod
    async def set_comment_hidden(
        self, id: int, hidden: bool, *, actor: Actor
    ) -> Comment | None: ...


class CommentService(CommentServiceContract):
    def __init__(
        self,
        comment_repository: CommentRepositoryContract,
        ad_reader: AdRepositoryContract,
        db_session: AsyncSession,
    ) -> None:
        self._comment_repository = comment_repository
        self._ad_reader = ad_reader
        self._db_session = db_session

    async def list_visible_comments(self, ad_id: int, viewer: Actor | None = None) -> list[Comment]:
        ad = await self._ad_reader.get_ad(ad_id, include_hidden=True)
        if ad is None or not ad.can_view_comments(viewer):
            raise CommentAdNotFoundError
        return await self._comment_repository.list_visible_comments(ad_id)

    async def create_comment(self, *, ad_id: int, actor: Actor, content: str) -> int:
        normalized_content = _normalize_comment_content(content)
        ad = await self._ad_reader.get_ad(ad_id, for_update=True)
        if ad is None or not ad.can_comment(actor):
            raise CommentAdNotFoundError
        comment_id = await self._comment_repository.create_comment(
            ad_id=ad_id,
            author_id=actor.user_id,
            content=normalized_content,
        )
        await self._db_session.commit()
        return comment_id

    async def list_all_comments(self, *, actor: Actor) -> list[Comment]:
        require_staff(actor)
        return await self._comment_repository.list_all_comments()

    async def set_comment_hidden(self, id: int, hidden: bool, *, actor: Actor) -> Comment | None:
        require_staff(actor)
        comment = await self._comment_repository.set_comment_hidden(id, hidden)
        if comment is None:
            return None
        await self._db_session.commit()
        return comment
