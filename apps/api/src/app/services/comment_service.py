from abc import ABC, abstractmethod

from app.domain import User
from app.domain.comment import Comment
from app.repositories.ad_repository import AdRepositoryContract
from app.repositories.comment_repository import CommentRepositoryContract


class CommentAdNotFoundError(Exception):
    pass


class CommentServiceContract(ABC):
    @abstractmethod
    async def list_visible_comments(
        self, ad_id: int, viewer: User | None = None
    ) -> list[Comment]: ...

    @abstractmethod
    async def create_comment(self, *, ad_id: int, author_id: int, content: str) -> int: ...

    @abstractmethod
    async def list_all_comments(self) -> list[Comment]: ...

    @abstractmethod
    async def set_comment_hidden(self, id: int, hidden: bool) -> Comment | None: ...


class CommentService(CommentServiceContract):
    def __init__(
        self,
        comment_repository: CommentRepositoryContract,
        ad_reader: AdRepositoryContract,
    ) -> None:
        self._comment_repository = comment_repository
        self._ad_reader = ad_reader

    async def list_visible_comments(self, ad_id: int, viewer: User | None = None) -> list[Comment]:
        ad = await self._ad_reader.get_ad(ad_id, include_hidden=True)
        if ad is None or ad.deleted_at is not None or not ad.is_visible_to(viewer):
            raise CommentAdNotFoundError
        return await self._comment_repository.list_visible_comments(ad_id)

    async def create_comment(self, *, ad_id: int, author_id: int, content: str) -> int:
        if await self._ad_reader.get_ad(ad_id, for_update=True) is None:
            raise CommentAdNotFoundError
        return await self._comment_repository.create_comment(
            ad_id=ad_id,
            author_id=author_id,
            content=content,
        )

    async def list_all_comments(self) -> list[Comment]:
        return await self._comment_repository.list_all_comments()

    async def set_comment_hidden(self, id: int, hidden: bool) -> Comment | None:
        return await self._comment_repository.set_comment_hidden(id, hidden)
