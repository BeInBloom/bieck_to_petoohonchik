from datetime import datetime
from typing import Annotated, Iterable, Self

from litestar.datastructures import UploadFile
from pydantic import BaseModel, ConfigDict, Field, Json, model_validator

from app.services.models import (
    AdChanges,
    AdGalleryChanges,
    AdImageSnapshot,
    AdView,
    CreateAdCommand,
)

# Supply the exact schema maximum too. Litestar converts validation bounds to float.
MAX_INT64 = 2**63 - 1

Int64Id = Annotated[int, Field(gt=0, le=MAX_INT64, json_schema_extra={"maximum": MAX_INT64})]


class AdImageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    url: str
    content_type: str
    size_bytes: int
    position: int
    original_filename: str

    @classmethod
    def from_snapshot(cls, image: AdImageSnapshot) -> "AdImageRead":
        return cls(
            id=image.id,
            url=f"/ads/{image.ad_id}/images/{image.id}/content",
            content_type=image.content_type,
            size_bytes=image.size_bytes,
            position=image.position,
            original_filename=image.original_filename,
        )


class AdRead(BaseModel):
    id: int
    title: str
    description: str
    contacts: str
    price_minor: int
    category_id: int
    owner_id: int
    created_at: datetime
    updated_at: datetime
    hidden_at: datetime | None
    deleted_at: datetime | None
    images: list[AdImageRead]
    is_owner: bool
    can_edit: bool
    can_delete: bool
    can_moderate: bool

    @classmethod
    def validate_value(cls, value: AdView) -> "AdRead":
        ad = value.ad
        return cls(
            id=ad.id,
            title=ad.title,
            description=ad.description,
            contacts=ad.contacts,
            price_minor=ad.price_minor,
            category_id=ad.category_id,
            owner_id=ad.owner_id,
            created_at=ad.created_at,
            updated_at=ad.updated_at,
            hidden_at=ad.hidden_at,
            deleted_at=ad.deleted_at,
            images=[AdImageRead.from_snapshot(image) for image in ad.images],
            is_owner=value.is_owner,
            can_edit=value.can_edit,
            can_delete=value.can_delete,
            can_moderate=value.can_moderate,
        )

    @classmethod
    def validate_list(cls, values: Iterable[AdView]) -> list["AdRead"]:
        return [cls.validate_value(value) for value in values]


class AdsPageRead(BaseModel):
    items: list[AdRead]
    total: int
    limit: int
    offset: int


class AdCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=256)
    description: str = Field(min_length=1)
    contacts: str = Field(min_length=1)
    price_minor: int = Field(ge=0, le=MAX_INT64, json_schema_extra={"maximum": MAX_INT64})
    category_id: Int64Id

    def to_command(self) -> CreateAdCommand:
        return CreateAdCommand(
            title=self.title,
            description=self.description,
            contacts=self.contacts,
            price_minor=self.price_minor,
            category_id=self.category_id,
        )


class AdUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str | None = Field(default=None, min_length=1, max_length=256)
    description: str | None = Field(default=None, min_length=1)
    contacts: str | None = Field(default=None, min_length=1)
    price_minor: int | None = Field(
        default=None,
        ge=0,
        le=MAX_INT64,
        json_schema_extra={"maximum": MAX_INT64},
    )
    category_id: Int64Id | None = None

    @model_validator(mode="after")
    def reject_explicit_nulls(self) -> Self:
        null_fields = self.model_fields_set.intersection(type(self).model_fields)
        null_fields = {name for name in null_fields if getattr(self, name) is None}
        if null_fields:
            raise ValueError(f"fields must not be null: {', '.join(sorted(null_fields))}")
        return self

    def to_changes(self) -> AdChanges:
        return AdChanges(**self.model_dump(exclude_unset=True))


class AdImageOrder(BaseModel):
    image_ids: list[Int64Id] = Field(max_length=10)


class AdCreated(BaseModel):
    status: str = "ok"
    id: int


class AdEditPayload(AdCreate):
    original_image_ids: list[Int64Id] = Field(max_length=10)
    image_order: list[Int64Id] = Field(max_length=10)
    deleted_image_ids: list[Int64Id] = Field(max_length=10)

    def to_changes(self) -> AdChanges:
        return AdChanges(
            title=self.title,
            description=self.description,
            contacts=self.contacts,
            price_minor=self.price_minor,
            category_id=self.category_id,
        )

    def to_gallery(self) -> AdGalleryChanges:
        return AdGalleryChanges(
            original_image_ids=tuple(self.original_image_ids),
            image_order=tuple(self.image_order),
            deleted_image_ids=tuple(self.deleted_image_ids),
        )


class AdEditForm(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True, extra="forbid")

    payload: Json[AdEditPayload]
    images: list[UploadFile] = Field(default_factory=list)
