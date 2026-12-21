from collections.abc import Callable
from dataclasses import FrozenInstanceError
from datetime import datetime, timezone
from io import BytesIO
from unittest.mock import AsyncMock, Mock

import pytest
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain import Actor, Ad, Category, UserRole
from app.domain.ad import AdImage, AdLifecycle
from app.repositories.ad_repository import AdRepositoryContract
from app.repositories.category_repository import CategoryRepositoryContract
from app.services.ad_exceptions import (
    AdNotFoundError,
    AdPermissionDeniedError,
    InvalidAdContactsError,
    InvalidAdImageError,
)
from app.services.ad_image_storage import AdImageStorage
from app.services.ad_image_validation import validate_image
from app.services.ad_service import MAX_AD_IMAGES, AdService
from app.services.exceptions import (
    CategoryNotFoundError,
    InvalidAdDataError,
    InvalidAdPriceError,
    PermissionDeniedError,
)
from app.services.models import (
    AdChanges,
    AdGalleryChanges,
    AdImageContent,
    AdImageUpload,
    CreateAdCommand,
)


def make_image_content(image_format: str = "PNG", size: tuple[int, int] = (2, 2)) -> bytes:
    buffer = BytesIO()
    Image.new("RGB", size, color=(120, 40, 30)).save(buffer, format=image_format)
    return buffer.getvalue()


PNG_CONTENT = make_image_content()


def make_ad(*, owner_id: int = 23, hidden: bool = False, deleted: bool = False) -> Ad:
    now = datetime.now(timezone.utc)
    return Ad(
        id=17,
        title="Puppy",
        description="Healthy puppy",
        contacts="@owner",
        price_minor=150_000,
        category_id=5,
        owner_id=owner_id,
        created_at=now,
        updated_at=now,
        hidden_at=now if hidden else None,
        deleted_at=now if deleted else None,
        images=[],
    )


def make_actor(*, id: int = 23, role: UserRole = UserRole.USER) -> Actor:
    return Actor(user_id=id, role=role)


@pytest.mark.parametrize(
    ("hidden", "deleted", "expected"),
    [
        (False, False, AdLifecycle.ACTIVE),
        (True, False, AdLifecycle.HIDDEN),
        (False, True, AdLifecycle.DELETED),
        (True, True, AdLifecycle.DELETED),
    ],
)
def test_ad_lifecycle_is_computed_with_deleted_priority(
    hidden: bool,
    deleted: bool,
    expected: AdLifecycle,
) -> None:
    assert make_ad(hidden=hidden, deleted=deleted).lifecycle is expected


def test_ad_supports_hide_unhide_and_delete_transitions() -> None:
    ad = make_ad()

    ad.hide()
    assert ad.lifecycle is AdLifecycle.HIDDEN

    ad.unhide()
    assert ad.lifecycle is AdLifecycle.ACTIVE

    ad.delete()
    assert ad.lifecycle is AdLifecycle.DELETED
    assert ad.hidden_at is None


def test_deleting_hidden_ad_preserves_hidden_timestamp() -> None:
    ad = make_ad(hidden=True)
    hidden_at = ad.hidden_at

    ad.delete()

    assert ad.lifecycle is AdLifecycle.DELETED
    assert ad.hidden_at == hidden_at
    assert ad.deleted_at is not None


def make_service() -> tuple[AdService, AsyncMock, AsyncMock, Mock, AsyncMock]:
    ad_repository = AsyncMock(spec=AdRepositoryContract)
    category_repository = AsyncMock(spec=CategoryRepositoryContract)
    image_storage = Mock(spec=AdImageStorage)
    db_session = AsyncMock(spec=AsyncSession)
    service = AdService(ad_repository, category_repository, image_storage, db_session)
    return service, ad_repository, category_repository, image_storage, db_session


def png_upload(*, content: bytes = PNG_CONTENT) -> AdImageUpload:
    return AdImageUpload(filename="puppy.png", content_type="image/png", content=content)


def test_image_payload_reprs_hide_binary_content() -> None:
    content = b"\x00secret-binary-content\xff"
    payloads = (
        AdImageUpload(filename="puppy.png", content_type="image/png", content=content),
        AdImageContent(content=content, content_type="image/png"),
    )

    for payload in payloads:
        assert repr(content) not in repr(payload)
        assert "secret-binary-content" not in repr(payload)


@pytest.mark.asyncio
async def test_list_ads_combines_search_category_and_owner_aware_dto() -> None:
    service, ad_repository, category_repository, _, db_session = make_service()
    ad = make_ad()
    ad_repository.list_ads.return_value = ([ad], 42)
    category_repository.get_category_by_id.return_value = Category(id=5, name="Dogs", slug="dogs")

    page = await service.list_ads(
        limit=10,
        offset=40,
        viewer=make_actor(),
        search="  puppy  ",
        category_id=5,
    )

    assert page.items[0].ad.id == ad.id
    assert page.items[0].is_owner is True
    assert page.items[0].can_edit is True
    assert page.total == 42
    assert page.limit == 10
    assert page.offset == 40
    category_repository.get_category_by_id.assert_awaited_once_with(5)
    category_repository.get_category_for_ad.assert_not_awaited()
    ad_repository.list_ads.assert_awaited_once_with(10, 40, search="puppy", category_id=5)
    db_session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_list_ads_rejects_missing_category_filter() -> None:
    service, ad_repository, category_repository, _, _ = make_service()
    category_repository.get_category_by_id.return_value = None

    with pytest.raises(CategoryNotFoundError):
        await service.list_ads(10, 0, category_id=999)

    ad_repository.list_ads.assert_not_awaited()


@pytest.mark.asyncio
async def test_list_own_ads_includes_staff_hidden_but_not_deleted() -> None:
    service, ad_repository, _, _, _ = make_service()
    owner = make_actor()
    ad_repository.list_ads.return_value = ([make_ad(hidden=True)], 1)

    page = await service.list_own_ads(20, 0, owner)

    assert page.items[0].ad.hidden_at is not None
    ad_repository.list_ads.assert_awaited_once_with(
        20,
        0,
        owner_id=owner.user_id,
        include_hidden=True,
    )


@pytest.mark.asyncio
async def test_create_ad_persists_contacts_and_owner() -> None:
    service, ad_repository, category_repository, _, db_session = make_service()
    ad_repository.create_ad.return_value = 17
    category_repository.get_category_for_ad.return_value = Category(id=5, name="Dogs", slug="dogs")

    created_id = await service.create_ad(
        CreateAdCommand(
            title="Puppy",
            description="Healthy puppy",
            contacts="@owner",
            price_minor=150_000,
            category_id=5,
        ),
        actor=make_actor(),
    )

    category_repository.get_category_for_ad.assert_awaited_once_with(5)
    assert created_id == 17
    ad_repository.create_ad.assert_awaited_once_with(
        title="Puppy",
        description="Healthy puppy",
        contacts="@owner",
        price_minor=150_000,
        category_id=5,
        owner_id=23,
    )
    db_session.commit.assert_awaited_once_with()


@pytest.mark.parametrize(
    "invalid_command",
    [
        lambda: CreateAdCommand(" ", "Description", "@owner", 1, 1),
        lambda: CreateAdCommand("Title", " ", "@owner", 1, 1),
        lambda: CreateAdCommand("Title", "Description", " ", 1, 1),
        lambda: CreateAdCommand("Title", "Description", "@owner", -1, 1),
        lambda: CreateAdCommand("Title", "Description", "@owner", 2**63, 1),
        lambda: CreateAdCommand("Title", "Description", "@owner", 1, 0),
        lambda: CreateAdCommand("Title", "Description", "@owner", 1, 2**63),
        lambda: CreateAdCommand("a" * 257, "Description", "@owner", 1, 1),
        lambda: AdChanges(title="bad\x00title"),
        lambda: AdChanges(description="bad\x1fdescription"),
        lambda: AdChanges(contacts="bad\x7fcontacts"),
        lambda: AdChanges(title=" "),
        lambda: AdChanges(description=" "),
        lambda: AdChanges(contacts=" "),
        lambda: AdChanges(price_minor=-1),
        lambda: AdChanges(price_minor=2**63),
        lambda: AdChanges(category_id=0),
        lambda: AdChanges(category_id=2**63),
        lambda: AdChanges(title="a" * 257),
    ],
)
def test_ad_commands_validate_every_supplied_field(
    invalid_command: Callable[[], object],
) -> None:
    with pytest.raises(ValueError) as error:
        invalid_command()
    assert isinstance(error.value, InvalidAdDataError)


def test_ad_commands_preserve_specialized_errors() -> None:
    with pytest.raises(InvalidAdPriceError):
        AdChanges(price_minor=-1)
    with pytest.raises(InvalidAdContactsError):
        CreateAdCommand("Title", "Description", " ", 0, 1)


def test_ad_commands_are_frozen_and_accept_zero_price() -> None:
    command = CreateAdCommand("Title", "Description", "@owner", 0, 1)
    changes = AdChanges(price_minor=0)
    gallery = AdGalleryChanges((1,), (1,), ())

    assert command.price_minor == 0
    assert changes.price_minor == 0
    assert gallery.original_image_ids == (1,)
    assert gallery.image_order == (1,)
    assert gallery.deleted_image_ids == ()
    for value in (command, changes):
        with pytest.raises(FrozenInstanceError):
            setattr(value, "price_minor", 1)
    with pytest.raises(FrozenInstanceError):
        setattr(gallery, "image_order", ())


@pytest.mark.asyncio
async def test_hidden_ad_is_404_for_public_but_available_to_owner() -> None:
    service, ad_repository, _, _, _ = make_service()
    ad = make_ad(hidden=True)
    ad_repository.get_ad.return_value = ad

    assert await service.get_ad(ad.id) is None
    owner_view = await service.get_ad(ad.id, make_actor())
    other_view = await service.get_ad(ad.id, make_actor(id=99))

    assert owner_view is not None and owner_view.ad.id == ad.id
    assert other_view is None


@pytest.mark.asyncio
async def test_deleted_ad_is_available_only_to_staff() -> None:
    service, ad_repository, _, _, _ = make_service()
    ad = make_ad(deleted=True)
    ad_repository.get_ad.return_value = ad

    assert await service.get_ad(ad.id, make_actor()) is None
    staff_view = await service.get_ad(ad.id, make_actor(role=UserRole.STAFF))

    assert staff_view is not None and staff_view.can_moderate is False


@pytest.mark.asyncio
async def test_owner_can_update_ad() -> None:
    service, ad_repository, category_repository, _, db_session = make_service()
    ad = make_ad()
    ad_repository.get_ad.return_value = ad
    category_repository.get_category_for_ad.return_value = Category(
        id=8, name="Puppies", slug="puppies"
    )

    view = await service.update_ad(
        ad.id,
        make_actor(),
        AdChanges(title="New title", contacts="new@example.com", category_id=8),
    )

    assert view.ad.title == "New title"
    assert view.ad.contacts == "new@example.com"
    category_repository.get_category_for_ad.assert_awaited_once_with(8)
    assert view.ad.category_id == 8
    ad_repository.save_ad.assert_awaited_once_with(ad)
    db_session.commit.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_non_owner_cannot_update_or_delete_ad() -> None:
    service, ad_repository, _, _, _ = make_service()
    ad_repository.get_ad.return_value = make_ad()

    with pytest.raises(AdPermissionDeniedError):
        await service.update_ad(17, make_actor(id=99), AdChanges(title="Stolen"))
    with pytest.raises(AdPermissionDeniedError):
        await service.delete_ad(17, make_actor(id=99))

    ad_repository.save_ad.assert_not_awaited()


@pytest.mark.asyncio
async def test_delete_is_soft_and_staff_can_delete_another_users_ad() -> None:
    service, ad_repository, _, _, db_session = make_service()
    ad = make_ad()
    ad_repository.get_ad.return_value = ad

    await service.delete_ad(ad.id, make_actor(id=99, role=UserRole.STAFF))

    assert ad.deleted_at is not None
    ad_repository.save_ad.assert_awaited_once_with(ad)
    db_session.commit.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_only_staff_can_hide_and_unhide() -> None:
    service, ad_repository, _, _, db_session = make_service()
    ad = make_ad()
    ad_repository.get_ad.return_value = ad

    with pytest.raises(PermissionDeniedError, match="permission denied"):
        await service.set_ad_hidden(ad.id, make_actor(), True)
    ad_repository.get_ad.assert_not_awaited()

    staff = make_actor(id=99, role=UserRole.STAFF)
    hidden_view = await service.set_ad_hidden(ad.id, staff, True)
    assert hidden_view.ad.hidden_at is not None

    unhidden_view = await service.set_ad_hidden(ad.id, staff, False)
    assert unhidden_view.ad.hidden_at is None
    assert db_session.commit.await_count == 2


@pytest.mark.asyncio
async def test_update_returns_404_for_missing_ad() -> None:
    service, ad_repository, _, _, _ = make_service()
    ad_repository.get_ad.return_value = None

    with pytest.raises(AdNotFoundError):
        await service.update_ad(999, make_actor(), AdChanges(title="Missing"))


@pytest.mark.asyncio
async def test_add_images_persists_ordered_metadata_and_file_content(monkeypatch) -> None:
    service, ad_repository, _, image_storage, db_session = make_service()
    ad = make_ad()
    ad_repository.get_ad.return_value = ad

    async def list_images(ad_id: int) -> list[AdImage]:
        return sorted(ad.images, key=lambda image: image.position)

    async def add_image(**kwargs) -> AdImage:
        image = AdImage(id=40 + len(ad.images) + 1, **kwargs)
        ad.images.append(image)
        return image

    ad_repository.list_images.side_effect = list_images
    ad_repository.add_image.side_effect = add_image

    validate = Mock(wraps=validate_image)
    monkeypatch.setattr("app.services.ad_service.validate_image", validate)
    view = await service.add_images(ad.id, make_actor(), [png_upload(), png_upload()])

    assert isinstance(view.ad.images, tuple)
    assert [image.position for image in view.ad.images] == [0, 1]
    assert [image.original_filename for image in view.ad.images] == ["puppy.png", "puppy.png"]
    assert validate.call_count == 2
    assert image_storage.save.call_count == 2
    first_save = image_storage.save.call_args_list[0].kwargs
    assert first_save["content"] == PNG_CONTENT
    assert first_save["storage_key"].startswith(f"ads/{ad.id}/")
    assert first_save["storage_key"].endswith(".png")
    db_session.commit.assert_awaited_once_with()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "upload",
    [
        AdImageUpload(filename="bad.txt", content_type="text/plain", content=b"not an image"),
        AdImageUpload(filename="fake.png", content_type="image/png", content=b"not an image"),
        AdImageUpload(filename="fake.png", content_type="image/jpeg", content=PNG_CONTENT),
        AdImageUpload(
            filename="truncated.png",
            content_type="image/png",
            content=PNG_CONTENT[:-12],
        ),
        AdImageUpload(filename="empty.png", content_type="image/png", content=b""),
        AdImageUpload(
            filename="large.png",
            content_type="image/png",
            content=PNG_CONTENT + b"0" * (5 * 1024 * 1024),
        ),
    ],
)
async def test_image_validation_rejects_invalid_type_size_and_mime_mismatch(
    upload: AdImageUpload,
) -> None:
    service, ad_repository, _, image_storage, _ = make_service()
    ad_repository.get_ad.return_value = make_ad()
    ad_repository.list_images.return_value = []

    with pytest.raises(InvalidAdImageError):
        await service.add_images(17, make_actor(), [upload])

    image_storage.save.assert_not_called()
    ad_repository.add_image.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("image_format", "content_type"),
    [("JPEG", "image/jpeg"), ("WEBP", "image/webp")],
)
async def test_image_validation_decodes_supported_jpeg_and_webp(
    image_format: str, content_type: str
) -> None:
    service, ad_repository, _, image_storage, _ = make_service()
    ad_repository.get_ad.return_value = make_ad()
    ad_repository.list_images.return_value = []
    ad_repository.add_image.side_effect = lambda **kwargs: AdImage(id=1, **kwargs)
    upload = AdImageUpload(
        filename=f"image.{image_format.lower()}",
        content_type=content_type,
        content=make_image_content(image_format),
    )

    await service.add_images(17, make_actor(), [upload])

    image_storage.save.assert_called_once()
    assert ad_repository.add_image.await_args.kwargs["content_type"] == content_type


@pytest.mark.asyncio
async def test_add_images_enforces_ten_image_limit() -> None:
    service, ad_repository, _, image_storage, _ = make_service()
    ad_repository.get_ad.return_value = make_ad()
    ad_repository.list_images.return_value = [
        AdImage(id=index, ad_id=17, position=index) for index in range(MAX_AD_IMAGES)
    ]

    with pytest.raises(InvalidAdImageError, match="at most 10"):
        await service.add_images(17, make_actor(), [png_upload()])

    image_storage.save.assert_not_called()


@pytest.mark.asyncio
async def test_replace_images_stores_new_files_before_deleting_old_files() -> None:
    service, ad_repository, _, image_storage, db_session = make_service()
    old_image = AdImage(
        id=1,
        ad_id=17,
        storage_key="ads/17/old.png",
        original_filename="old.png",
        content_type="image/png",
        size_bytes=20,
        position=0,
    )
    ad = make_ad()
    ad.images = [old_image]
    ad_repository.get_ad.return_value = ad

    async def list_images(ad_id: int) -> list[AdImage]:
        return list(ad.images)

    async def add_image(**kwargs) -> AdImage:
        image = AdImage(id=2, **kwargs)
        ad.images.append(image)
        return image

    async def delete_images(images: list[AdImage]) -> None:
        for image in images:
            ad.images.remove(image)

    ad_repository.list_images.side_effect = list_images
    ad_repository.add_image.side_effect = add_image
    ad_repository.delete_images.side_effect = delete_images

    view = await service.replace_images(ad.id, make_actor(), [png_upload()])

    assert [image.id for image in view.ad.images] == [2]
    assert view.ad.images[0].position == 0
    image_storage.save.assert_called_once()
    image_storage.delete.assert_not_called()
    db_session.commit.assert_awaited_once_with()
    cleanup = ad_repository.register_transaction_cleanup.call_args_list[-1].kwargs["after_commit"]
    cleanup()
    image_storage.delete.assert_called_once_with("ads/17/old.png")


@pytest.mark.asyncio
async def test_reorder_images_requires_exact_image_set_and_updates_primary_image() -> None:
    service, ad_repository, _, _, db_session = make_service()
    first = AdImage(id=1, ad_id=17, position=0)
    second = AdImage(id=2, ad_id=17, position=1)
    ad = make_ad()
    ad.images = [first, second]
    ad_repository.get_ad.return_value = ad
    ad_repository.list_images.side_effect = lambda ad_id: sorted(
        ad.images, key=lambda image: image.position
    )

    async def save_image_order(images: list[AdImage]) -> None:
        for position, image in enumerate(images):
            image.position = position

    ad_repository.save_image_order.side_effect = save_image_order

    with pytest.raises(InvalidAdImageError):
        await service.reorder_images(ad.id, make_actor(), [first.id])

    ad_repository.save_image_order.assert_not_awaited()
    db_session.commit.assert_not_awaited()
    view = await service.reorder_images(ad.id, make_actor(), [second.id, first.id])

    assert [image.id for image in view.ad.images] == [second.id, first.id]
    assert [image.position for image in view.ad.images] == [0, 1]
    ad_repository.save_image_order.assert_awaited_once_with([second, first])
    ad_repository.save_ad.assert_not_awaited()
    db_session.commit.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_delete_image_removes_file_and_normalizes_order() -> None:
    service, ad_repository, _, image_storage, db_session = make_service()
    first = AdImage(id=1, ad_id=17, position=0, storage_key="first")
    second = AdImage(id=2, ad_id=17, position=1, storage_key="second")
    ad = make_ad()
    ad.images = [first, second]
    ad_repository.get_ad.return_value = ad
    ad_repository.get_image.return_value = first
    ad_repository.list_images.side_effect = lambda ad_id: list(ad.images)

    async def save_image_order(images: list[AdImage]) -> None:
        for position, image in enumerate(images):
            image.position = position

    ad_repository.save_image_order.side_effect = save_image_order

    await service.delete_image(ad.id, first.id, make_actor())

    assert ad.images == [second]
    assert second.position == 0
    ad_repository.save_image_order.assert_awaited_once_with([second])
    ad_repository.save_ad.assert_not_awaited()
    image_storage.delete.assert_not_called()
    db_session.commit.assert_awaited_once_with()
    cleanup = ad_repository.register_transaction_cleanup.call_args.kwargs["after_commit"]
    cleanup()
    image_storage.delete.assert_called_once_with("first")


@pytest.mark.asyncio
async def test_get_image_content_uses_ad_visibility() -> None:
    service, ad_repository, _, image_storage, _ = make_service()
    ad = make_ad()
    image = AdImage(
        id=2,
        ad_id=ad.id,
        storage_key="ads/17/image.png",
        content_type="image/png",
    )
    ad_repository.get_ad.return_value = ad
    ad_repository.get_image.return_value = image
    image_storage.read.return_value = PNG_CONTENT

    result = await service.get_image_content(ad.id, image.id)

    assert result is not None
    assert result.content == PNG_CONTENT
    assert result.content_type == "image/png"

    ad.hidden_at = datetime.now(timezone.utc)
    assert await service.get_image_content(ad.id, image.id) is None
    assert await service.get_image_content(ad.id, image.id, make_actor()) is not None


@pytest.mark.asyncio
async def test_image_validation_rejects_pixel_bomb_before_storage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.services.ad_image_validation.MAX_AD_IMAGE_PIXELS", 4)
    service, ad_repository, _, image_storage, _ = make_service()
    ad_repository.get_ad.return_value = make_ad()
    ad_repository.list_images.return_value = []
    upload = AdImageUpload(
        filename="bomb.png",
        content_type="image/png",
        content=make_image_content(size=(3, 3)),
    )

    with pytest.raises(InvalidAdImageError, match="megapixels"):
        await service.add_images(17, make_actor(), [upload])

    image_storage.save.assert_not_called()
    ad_repository.add_image.assert_not_awaited()


@pytest.mark.parametrize(
    ("hidden", "deleted"), [(False, False), (True, False), (False, True), (True, True)]
)
def test_ad_permissions_by_lifecycle_and_role(hidden: bool, deleted: bool) -> None:
    ad = make_ad(hidden=hidden, deleted=deleted)
    owner = make_actor()
    other = make_actor(id=24)
    staff = make_actor(id=25, role=UserRole.STAFF)
    active = not hidden and not deleted

    for viewer in (None, other, owner, staff):
        manager = viewer in (owner, staff) and not deleted
        assert ad.is_visible_to(viewer) == (active or manager or viewer == staff)
        assert ad.can_manage(viewer) == manager
        assert ad.can_moderate(viewer) == (viewer == staff and not deleted)
        assert ad.can_view_comments(viewer) == (active or manager)
        assert ad.can_comment(viewer) == (active and viewer is not None)


@pytest.mark.asyncio
async def test_staff_cannot_moderate_a_deleted_ad() -> None:
    service, repository, _, _, session = make_service()
    repository.get_ad.return_value = make_ad(hidden=True, deleted=True)
    with pytest.raises(AdNotFoundError):
        await service.set_ad_hidden(17, make_actor(role=UserRole.STAFF), False)
    repository.save_ad.assert_not_awaited()
    session.commit.assert_not_awaited()
