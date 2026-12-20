from dataclasses import dataclass
from datetime import datetime

from app.domain import User


@dataclass(frozen=True, slots=True)
class AdImageSnapshot:
    id: int
    ad_id: int
    content_type: str
    size_bytes: int
    position: int
    original_filename: str


@dataclass(frozen=True, slots=True)
class AdSnapshot:
    id: int
    title: str
    description: str
    contacts: str
    price_minor: int
    category_id: int
    owner_id: int
    created_at: datetime
    updated_at: datetime
    published_at: datetime | None
    hidden_at: datetime | None
    deleted_at: datetime | None
    images: list[AdImageSnapshot]


@dataclass(slots=True)
class AdView:
    ad: AdSnapshot
    is_owner: bool = False
    can_edit: bool = False
    can_delete: bool = False
    can_moderate: bool = False


@dataclass(slots=True)
class AdsPage:
    items: list[AdView]
    total: int
    limit: int
    offset: int


@dataclass(slots=True)
class AdChanges:
    title: str | None = None
    description: str | None = None
    contacts: str | None = None
    price_minor: int | None = None
    category_id: int | None = None


@dataclass(slots=True)
class AdImageUpload:
    filename: str
    content_type: str
    content: bytes


@dataclass(slots=True)
class AdImageContent:
    content: bytes
    content_type: str


@dataclass(slots=True)
class AuthResult:
    user: User
    session_token: str


@dataclass(slots=True)
class AdGalleryChanges:
    original_image_ids: list[int]
    image_order: list[int]
    deleted_image_ids: list[int]
