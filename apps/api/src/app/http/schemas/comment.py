from datetime import datetime
from typing import Iterable, Self

from pydantic import BaseModel, ConfigDict, Field

from app.services.comment_service import MAX_COMMENT_CONTENT_LENGTH

MAX_INT64 = 2**63 - 1


class CommentAuthorRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    display_name: str


class CommentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ad_id: int
    content: str
    created_at: datetime
    author: CommentAuthorRead

    @classmethod
    def validate_value(cls, value: object) -> Self:
        return cls.model_validate(value, from_attributes=True)

    @classmethod
    def validate_list(cls, values: Iterable[object]) -> list[Self]:
        return [cls.validate_value(value) for value in values]


class StaffCommentRead(CommentRead):
    hidden_at: datetime | None


class CommentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    content: str = Field(min_length=1, max_length=MAX_COMMENT_CONTENT_LENGTH)


class CommentCreated(BaseModel):
    status: str = "ok"
    id: int


class CommentVisibilityUpdate(BaseModel):
    hidden: bool
