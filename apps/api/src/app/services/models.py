import re
from dataclasses import dataclass, field
from datetime import datetime

from app.domain import RawSessionToken, User
from app.services.ad_exceptions import InvalidAdContactsError
from app.services.exceptions import InvalidAdDataError, InvalidAdPriceError

# Keep tabs and line breaks in user-entered text.
_INVALID_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")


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
    hidden_at: datetime | None
    deleted_at: datetime | None
    images: tuple[AdImageSnapshot, ...]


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


@dataclass(frozen=True, slots=True)
class CreateAdCommand:
    title: str
    description: str
    contacts: str
    price_minor: int
    category_id: int

    def __post_init__(self) -> None:
        _validate_ad_title(self.title)
        _validate_ad_description(self.description)
        _validate_ad_contacts(self.contacts)
        _validate_ad_price(self.price_minor)
        _validate_ad_category_id(self.category_id)


@dataclass(frozen=True, slots=True)
class AdChanges:
    title: str | None = None
    description: str | None = None
    contacts: str | None = None
    price_minor: int | None = None
    category_id: int | None = None

    def __post_init__(self) -> None:
        if self.title is not None:
            _validate_ad_title(self.title)
        if self.description is not None:
            _validate_ad_description(self.description)
        if self.contacts is not None:
            _validate_ad_contacts(self.contacts)
        if self.price_minor is not None:
            _validate_ad_price(self.price_minor)
        if self.category_id is not None:
            _validate_ad_category_id(self.category_id)


def _validate_ad_title(title: str) -> None:
    if _INVALID_CONTROL.search(title):
        raise InvalidAdDataError("ad title contains invalid control characters")
    if not title.strip():
        raise InvalidAdDataError("ad title must not be blank")
    if len(title) > 256:
        raise InvalidAdDataError("ad title must contain at most 256 characters")


def _validate_ad_description(description: str) -> None:
    if _INVALID_CONTROL.search(description):
        raise InvalidAdDataError("ad description contains invalid control characters")
    if not description.strip():
        raise InvalidAdDataError("ad description must not be blank")


def _validate_ad_contacts(contacts: str) -> None:
    if _INVALID_CONTROL.search(contacts):
        raise InvalidAdContactsError("ad contacts contain invalid control characters")
    if not contacts.strip():
        raise InvalidAdContactsError("ad contacts must not be blank")


def _validate_ad_price(price_minor: int) -> None:
    if not 0 <= price_minor <= 2**63 - 1:
        raise InvalidAdPriceError("ad price must be between 0 and 2^63 - 1 minor units")


def _validate_ad_category_id(category_id: int) -> None:
    if not 0 < category_id <= 2**63 - 1:
        raise InvalidAdDataError("ad category id must be between 1 and 2^63 - 1")


@dataclass(slots=True)
class AdImageUpload:
    filename: str
    content_type: str
    content: bytes = field(repr=False)


@dataclass(slots=True)
class AdImageContent:
    content: bytes = field(repr=False)
    content_type: str


@dataclass(slots=True)
class AuthResult:
    user: User
    session_token: RawSessionToken = field(repr=False)


@dataclass(frozen=True, slots=True)
class AdGalleryChanges:
    original_image_ids: tuple[int, ...]
    image_order: tuple[int, ...]
    deleted_image_ids: tuple[int, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "original_image_ids", tuple(self.original_image_ids))
        object.__setattr__(self, "image_order", tuple(self.image_order))
        object.__setattr__(self, "deleted_image_ids", tuple(self.deleted_image_ids))
