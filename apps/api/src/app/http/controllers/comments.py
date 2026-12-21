from typing import Annotated

from litestar import Controller, get, patch, post
from litestar.exceptions import NotFoundException
from litestar.params import Dependency, Parameter
from litestar.status_codes import HTTP_200_OK, HTTP_201_CREATED

from app.domain import Actor
from app.http.schemas.comment import (
    MAX_INT64,
    CommentCreate,
    CommentCreated,
    CommentRead,
    CommentVisibilityUpdate,
    StaffCommentRead,
)
from app.services.comment_service import CommentServiceContract


class CommentsController(Controller):
    path = "/ads/{ad_id:int}/comments"

    @get(status_code=HTTP_200_OK)
    async def list_comments(
        self,
        ad_id: Annotated[int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})],
        comment_service: Annotated[CommentServiceContract, Dependency(skip_validation=True)],
        current_actor: Annotated[Actor | None, Dependency(skip_validation=True)],
    ) -> list[CommentRead]:
        comments = await comment_service.list_visible_comments(ad_id, current_actor)

        return CommentRead.validate_list(comments)

    @post(status_code=HTTP_201_CREATED)
    async def post_comment(
        self,
        ad_id: Annotated[int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})],
        data: CommentCreate,
        comment_service: Annotated[CommentServiceContract, Dependency(skip_validation=True)],
        required_actor: Annotated[Actor, Dependency(skip_validation=True)],
    ) -> CommentCreated:
        id = await comment_service.create_comment(
            ad_id=ad_id,
            actor=required_actor,
            content=data.content,
        )

        return CommentCreated(status="ok", id=id)


class StaffCommentsController(Controller):
    path = "/staff/comments"

    @get(status_code=HTTP_200_OK)
    async def list_comments(
        self,
        comment_service: Annotated[CommentServiceContract, Dependency(skip_validation=True)],
        required_actor: Annotated[Actor, Dependency(skip_validation=True)],
    ) -> list[StaffCommentRead]:
        comments = await comment_service.list_all_comments(actor=required_actor)
        return StaffCommentRead.validate_list(comments)

    @patch("/{id:int}", status_code=HTTP_200_OK)
    async def patch_comment_visibility(
        self,
        id: Annotated[int, Parameter(gt=0, le=MAX_INT64, schema_extra={"maximum": MAX_INT64})],
        data: CommentVisibilityUpdate,
        comment_service: Annotated[CommentServiceContract, Dependency(skip_validation=True)],
        required_actor: Annotated[Actor, Dependency(skip_validation=True)],
    ) -> StaffCommentRead:
        comment = await comment_service.set_comment_hidden(
            id,
            data.hidden,
            actor=required_actor,
        )

        if comment is None:
            raise NotFoundException("comment not found")

        return StaffCommentRead.validate_value(comment)
