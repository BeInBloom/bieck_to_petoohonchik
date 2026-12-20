from abc import ABC, abstractmethod
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.domain.comment import Comment


class CommentRepositoryContract(ABC):
    @abstractmethod
    async def list_visible_comments(self, ad_id: int) -> list[Comment]: ...

    @abstractmethod
    async def list_all_comments(self) -> list[Comment]: ...

    @abstractmethod
    async def create_comment(self, *, ad_id: int, author_id: int, content: str) -> int: ...

    @abstractmethod
    async def set_comment_hidden(self, id: int, hidden: bool) -> Comment | None: ...


class CommentRepository(CommentRepositoryContract):
    def __init__(self, db_session: AsyncSession) -> None:
        self._db_session = db_session

    async def list_visible_comments(self, ad_id: int) -> list[Comment]:
        stmt = (
            select(Comment)
            .options(joinedload(Comment.author))
            .where(Comment.ad_id == ad_id, Comment.hidden_at.is_(None))
            .order_by(Comment.created_at, Comment.id)
        )
        result = await self._db_session.execute(stmt)
        return list(result.scalars().all())

    async def list_all_comments(self) -> list[Comment]:
        stmt = (
            select(Comment)
            .options(joinedload(Comment.author))
            .order_by(Comment.created_at, Comment.id)
        )
        result = await self._db_session.execute(stmt)
        return list(result.scalars().all())

    async def create_comment(self, *, ad_id: int, author_id: int, content: str) -> int:
        comment = Comment(ad_id=ad_id, author_id=author_id, content=content)
        self._db_session.add(comment)
        await self._db_session.flush()
        return comment.id

    async def set_comment_hidden(self, id: int, hidden: bool) -> Comment | None:
        stmt = select(Comment).options(joinedload(Comment.author)).where(Comment.id == id)
        result = await self._db_session.execute(stmt)
        comment = result.scalar_one_or_none()

        if comment is None:
            return None

        comment.hidden_at = datetime.now(timezone.utc) if hidden else None
        await self._db_session.flush()
        return comment
