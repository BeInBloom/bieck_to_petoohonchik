from typing import Iterable

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

MAX_INT64 = 2**63 - 1


class CategoryWrite(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    slug: str = Field(min_length=1, max_length=128, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    parent_id: int | None = Field(
        default=None,
        gt=0,
        le=MAX_INT64,
        json_schema_extra={"maximum": MAX_INT64},
    )


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    parent_id: int | None

    @classmethod
    def validate_list(cls, value: Iterable[object]) -> list["CategoryRead"]:
        return TypeAdapter(list["CategoryRead"]).validate_python(value, from_attributes=True)

    @classmethod
    def validate_value(cls, value: object) -> "CategoryRead":
        return cls.model_validate(value, from_attributes=True)
