from typing import Annotated

from litestar import Controller, get, patch, post
from litestar.exceptions import NotFoundException, PermissionDeniedException
from litestar.params import Dependency, Parameter
from litestar.status_codes import HTTP_200_OK, HTTP_201_CREATED

from app.domain import User, UserRole
from app.http.schemas.comment import (
    MAX_INT64,
    CommentCreate,
    CommentCreated,
    CommentRead,
    CommentVisibilityUpdate,
    StaffCommentRead,
)
from app.http.service_exception_mapper import service_exception_mapper
from app.services.comment_service import CommentAdNotFoundError, CommentServiceContract


class CommentsController(Controller):
    path = "/ads/{ad_id:int}/comments"

    @get(status_code=HTTP_200_OK)
    async def list_comments(
        self,
        ad_id: Annotated[int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})],
        comment_service: Annotated[CommentServiceContract, Dependency(skip_validation=True)],
        current_user: Annotated[User | None, Dependency(skip_validation=True)],
    ) -> list[CommentRead]:
        try:
            comments = await comment_service.list_visible_comments(ad_id, current_user)
        except CommentAdNotFoundError as error:
            service_exception_mapper.raise_http_exception(error)

        return CommentRead.validate_list(comments)

    @post(status_code=HTTP_201_CREATED)
    async def post_comment(
        self,
        ad_id: Annotated[int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})],
        data: CommentCreate,
        comment_service: Annotated[CommentServiceContract, Dependency(skip_validation=True)],
        required_current_user: Annotated[User, Dependency(skip_validation=True)],
    ) -> CommentCreated:
        try:
            id = await comment_service.create_comment(
                ad_id=ad_id,
                author_id=required_current_user.id,
                content=data.content,
            )
        except CommentAdNotFoundError as error:
            service_exception_mapper.raise_http_exception(error)

        return CommentCreated(status="ok", id=id)


class StaffCommentsController(Controller):
    path = "/staff/comments"

    @get(status_code=HTTP_200_OK)
    async def list_comments(
        self,
        comment_service: Annotated[CommentServiceContract, Dependency(skip_validation=True)],
        required_current_user: Annotated[User, Dependency(skip_validation=True)],
    ) -> list[StaffCommentRead]:
        self._require_staff(required_current_user)
        comments = await comment_service.list_all_comments()
        return StaffCommentRead.validate_list(comments)

    @patch("/{id:int}", status_code=HTTP_200_OK)
    async def patch_comment_visibility(
        self,
        id: Annotated[int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})],
        data: CommentVisibilityUpdate,
        comment_service: Annotated[CommentServiceContract, Dependency(skip_validation=True)],
        required_current_user: Annotated[User, Dependency(skip_validation=True)],
    ) -> StaffCommentRead:
        self._require_staff(required_current_user)
        comment = await comment_service.set_comment_hidden(id, data.hidden)

        if comment is None:
            raise NotFoundException("comment not found")

        return StaffCommentRead.validate_value(comment)

    def _require_staff(self, user: User) -> None:
        if user.role != UserRole.STAFF:
            raise PermissionDeniedException("staff access required")
