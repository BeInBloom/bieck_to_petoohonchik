import asyncio
import logging
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from uuid import uuid4

from app.domain import Ad, User, UserRole
from app.domain.ad import AdImage
from app.repositories.ad_repository import AdRepositoryContract
from app.repositories.category_repository import CategoryRepositoryContract
from app.services.ad_exceptions import (
    AdGalleryConflictError,
    AdNotFoundError,
    AdPermissionDeniedError,
    InvalidAdContactsError,
    InvalidAdImageError,
)
from app.services.ad_image_storage import AdImageStorage
from app.services.ad_image_validation import MAX_AD_IMAGES, validate_image
from app.services.exceptions import CategoryNotFoundError, InvalidAdPriceError
from app.services.models import (
    AdChanges,
    AdGalleryChanges,
    AdImageContent,
    AdImageSnapshot,
    AdImageUpload,
    AdSnapshot,
    AdsPage,
    AdView,
)

_IMAGE_EXTENSIONS = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}


class AdServiceContract(ABC):
    @abstractmethod
    async def get_ad(self, id: int, viewer: User | None = None) -> AdView | None: ...

    @abstractmethod
    async def list_ads(
        self,
        limit: int,
        offset: int,
        *,
        viewer: User | None = None,
        search: str | None = None,
        category_id: int | None = None,
    ) -> AdsPage: ...

    @abstractmethod
    async def list_own_ads(self, limit: int, offset: int, owner: User) -> AdsPage: ...

    @abstractmethod
    async def create_ad(
        self,
        *,
        title: str,
        description: str,
        contacts: str,
        price_minor: int,
        category_id: int,
        owner_id: int,
    ) -> int: ...

    @abstractmethod
    async def update_ad(self, id: int, actor: User, changes: AdChanges) -> AdView: ...

    @abstractmethod
    async def edit_ad(
        self,
        id: int,
        actor: User,
        changes: AdChanges,
        gallery: AdGalleryChanges,
        uploads: list[AdImageUpload],
    ) -> AdView: ...

    @abstractmethod
    async def delete_ad(self, id: int, actor: User) -> None: ...

    @abstractmethod
    async def set_ad_hidden(self, id: int, actor: User, hidden: bool) -> AdView: ...

    @abstractmethod
    async def add_images(self, id: int, actor: User, uploads: list[AdImageUpload]) -> AdView: ...

    @abstractmethod
    async def replace_images(
        self, id: int, actor: User, uploads: list[AdImageUpload]
    ) -> AdView: ...

    @abstractmethod
    async def reorder_images(self, id: int, actor: User, image_ids: list[int]) -> AdView: ...

    @abstractmethod
    async def delete_image(self, id: int, image_id: int, actor: User) -> None: ...

    @abstractmethod
    async def get_image_content(
        self, id: int, image_id: int, viewer: User | None = None
    ) -> AdImageContent | None: ...


class AdService(AdServiceContract):
    def __init__(
        self,
        ad_repo: AdRepositoryContract,
        category_repo: CategoryRepositoryContract,
        image_storage: AdImageStorage,
    ) -> None:
        self._ad_repo = ad_repo
        self._category_repo = category_repo
        self._image_storage = image_storage

    async def get_ad(self, id: int, viewer: User | None = None) -> AdView | None:
        ad = await self._ad_repo.get_ad(
            id,
            include_hidden=True,
            include_deleted=self._is_staff(viewer),
        )
        if ad is None or not ad.is_visible_to(viewer):
            return None
        return self._view(ad, viewer)

    async def list_ads(
        self,
        limit: int,
        offset: int,
        *,
        viewer: User | None = None,
        search: str | None = None,
        category_id: int | None = None,
    ) -> AdsPage:
        if category_id is not None:
            await self._require_category(category_id)

        normalized_search = search.strip() if search else None
        items, total = await self._ad_repo.list_ads(
            limit,
            offset,
            search=normalized_search or None,
            category_id=category_id,
        )
        return AdsPage(
            items=[self._view(ad, viewer) for ad in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def list_own_ads(self, limit: int, offset: int, owner: User) -> AdsPage:
        items, total = await self._ad_repo.list_ads(
            limit,
            offset,
            owner_id=owner.id,
            include_hidden=True,
        )
        return AdsPage(
            items=[self._view(ad, owner) for ad in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def create_ad(
        self,
        *,
        title: str,
        description: str,
        contacts: str,
        price_minor: int,
        category_id: int,
        owner_id: int,
    ) -> int:
        self._validate_price(price_minor)
        self._validate_contacts(contacts)
        await self._require_category(category_id)
        return await self._ad_repo.create_ad(
            title=title,
            description=description,
            contacts=contacts,
            price_minor=price_minor,
            category_id=category_id,
            owner_id=owner_id,
        )

    async def update_ad(self, id: int, actor: User, changes: AdChanges) -> AdView:
        ad = await self._get_manageable_ad(id, actor)
        await self._validate_changes(changes)
        self._apply_changes(ad, changes)
        await self._ad_repo.save_ad(ad)
        return self._view(ad, actor)

    async def edit_ad(
        self,
        id: int,
        actor: User,
        changes: AdChanges,
        gallery: AdGalleryChanges,
        uploads: list[AdImageUpload],
    ) -> AdView:
        ad = await self._get_manageable_ad(id, actor)
        current_ids = [image.id for image in ad.images]
        if current_ids != gallery.original_image_ids:
            raise AdGalleryConflictError
        if sorted(gallery.image_order + gallery.deleted_image_ids) != sorted(current_ids):
            raise InvalidAdImageError("each image must be retained or explicitly deleted")

        await self._validate_changes(changes)
        by_id = {image.id: image for image in ad.images}
        retained = [by_id[i] for i in gallery.image_order]
        removed = [by_id[i] for i in gallery.deleted_image_ids]
        added = await self._store_images(id, uploads, start_position=len(retained))
        self._apply_changes(ad, changes)
        for position, image in enumerate(retained):
            image.position = position
        ad.images = retained + added
        self._delete_files_after_commit([image.storage_key for image in removed])
        await self._ad_repo.save_ad(ad)
        return self._view(ad, actor)

    async def _validate_changes(self, changes: AdChanges) -> None:
        if changes.price_minor is not None:
            self._validate_price(changes.price_minor)
        if changes.contacts is not None:
            self._validate_contacts(changes.contacts)
        if changes.category_id is not None:
            await self._require_category(changes.category_id)

    @staticmethod
    def _apply_changes(ad: Ad, changes: AdChanges) -> None:
        for field in ("title", "description", "contacts", "price_minor", "category_id"):
            value = getattr(changes, field)
            if value is not None:
                setattr(ad, field, value)

    async def delete_ad(self, id: int, actor: User) -> None:
        ad = await self._get_manageable_ad(id, actor)
        ad.deleted_at = datetime.now(timezone.utc)
        await self._ad_repo.save_ad(ad)

    async def set_ad_hidden(self, id: int, actor: User, hidden: bool) -> AdView:
        if not self._is_staff(actor):
            raise AdPermissionDeniedError
        ad = await self._ad_repo.get_ad(id, include_hidden=True, for_update=True)
        if ad is None:
            raise AdNotFoundError
        ad.hidden_at = datetime.now(timezone.utc) if hidden else None
        await self._ad_repo.save_ad(ad)
        return self._view(ad, actor)

    async def add_images(self, id: int, actor: User, uploads: list[AdImageUpload]) -> AdView:
        ad = await self._get_manageable_ad(id, actor)
        existing_images = await self._ad_repo.list_images(id)
        await self._store_images(id, uploads, start_position=len(existing_images))
        ad.images = await self._ad_repo.list_images(id)
        return self._view(ad, actor)

    async def replace_images(self, id: int, actor: User, uploads: list[AdImageUpload]) -> AdView:
        ad = await self._get_manageable_ad(id, actor)
        old_images = await self._ad_repo.list_images(id)
        await self._store_images(id, uploads, start_position=0)
        await self._ad_repo.delete_images(old_images)
        self._delete_files_after_commit([image.storage_key for image in old_images])
        ad.images = await self._ad_repo.list_images(id)
        return self._view(ad, actor)

    async def reorder_images(self, id: int, actor: User, image_ids: list[int]) -> AdView:
        ad = await self._get_manageable_ad(id, actor)
        images = await self._ad_repo.list_images(id)
        images_by_id = {image.id: image for image in images}
        if len(image_ids) != len(images) or set(image_ids) != set(images_by_id):
            raise InvalidAdImageError("image_ids must contain every ad image exactly once")

        for position, image_id in enumerate(image_ids):
            images_by_id[image_id].position = position
        await self._ad_repo.save_ad(ad)
        ad.images = await self._ad_repo.list_images(id)
        return self._view(ad, actor)

    async def delete_image(self, id: int, image_id: int, actor: User) -> None:
        ad = await self._get_manageable_ad(id, actor)
        image = await self._ad_repo.get_image(ad_id=id, image_id=image_id)
        if image is None:
            raise AdNotFoundError("image not found")
        storage_key = image.storage_key
        if image in ad.images:
            ad.images.remove(image)
        await self._ad_repo.delete_images([image])

        remaining_images = await self._ad_repo.list_images(id)
        for position, remaining_image in enumerate(remaining_images):
            remaining_image.position = position
        await self._ad_repo.save_ad(ad)
        ad.images = remaining_images
        self._delete_files_after_commit([storage_key])

    async def get_image_content(
        self, id: int, image_id: int, viewer: User | None = None
    ) -> AdImageContent | None:
        ad_view = await self.get_ad(id, viewer)
        if ad_view is None:
            return None
        image = await self._ad_repo.get_image(ad_id=id, image_id=image_id)
        if image is None:
            return None
        try:
            content = await asyncio.to_thread(self._image_storage.read, image.storage_key)
        except FileNotFoundError:
            return None
        return AdImageContent(content=content, content_type=image.content_type)

    async def _get_manageable_ad(self, id: int, actor: User) -> Ad:
        # Filter by ownership before taking a write lock on the matching row.
        owner_id = None if self._is_staff(actor) else actor.id
        ad = await self._ad_repo.get_ad(id, include_hidden=True, for_update=True, owner_id=owner_id)
        if ad is None:
            if owner_id is not None and await self._ad_repo.get_ad(id, include_hidden=True):
                raise AdPermissionDeniedError
            raise AdNotFoundError
        if not ad.can_manage(actor):
            raise AdPermissionDeniedError
        return ad

    async def _store_images(
        self, ad_id: int, uploads: list[AdImageUpload], *, start_position: int
    ) -> list[AdImage]:
        if start_position + len(uploads) > MAX_AD_IMAGES:
            raise InvalidAdImageError(f"an ad can have at most {MAX_AD_IMAGES} images")
        content_types = [await asyncio.to_thread(validate_image, upload) for upload in uploads]
        images: list[AdImage] = []
        keys: list[str] = []
        if uploads:
            self._ad_repo.register_transaction_cleanup(
                after_commit=lambda: None,
                after_rollback=lambda: self._delete_files(keys),
            )
        for position, (upload, content_type) in enumerate(
            zip(uploads, content_types, strict=True), start=start_position
        ):
            extension = _IMAGE_EXTENSIONS[content_type]
            storage_key = f"ads/{ad_id}/{uuid4().hex}.{extension}"
            keys.append(storage_key)
            await asyncio.to_thread(
                self._image_storage.save, storage_key=storage_key, content=upload.content
            )
            image = await self._ad_repo.add_image(
                ad_id=ad_id,
                storage_key=storage_key,
                original_filename=self._normalize_filename(upload.filename),
                content_type=content_type,
                size_bytes=len(upload.content),
                position=position,
            )
            images.append(image)
        return images

    def _delete_files_after_commit(self, storage_keys: list[str]) -> None:
        if not storage_keys:
            return
        self._ad_repo.register_transaction_cleanup(
            after_commit=lambda: self._delete_files(storage_keys),
            after_rollback=lambda: None,
        )

    def _delete_files(self, storage_keys: list[str]) -> None:
        for storage_key in storage_keys:
            try:
                self._image_storage.delete(storage_key)
            except OSError:
                logging.getLogger(__name__).warning("Could not remove ad image %s", storage_key)

    async def _require_category(self, category_id: int) -> None:
        if await self._category_repo.get_category_by_id(category_id) is None:
            raise CategoryNotFoundError

    def _view(self, ad: Ad, viewer: User | None) -> AdView:
        is_owner = viewer is not None and ad.owner_id == viewer.id
        is_staff = self._is_staff(viewer)
        can_manage = not ad.deleted_at and ad.can_manage(viewer)
        snapshot = AdSnapshot(
            id=ad.id,
            title=ad.title,
            description=ad.description,
            contacts=ad.contacts,
            price_minor=ad.price_minor,
            category_id=ad.category_id,
            owner_id=ad.owner_id,
            created_at=ad.created_at,
            updated_at=ad.updated_at,
            published_at=ad.published_at,
            hidden_at=ad.hidden_at,
            deleted_at=ad.deleted_at,
            images=[
                AdImageSnapshot(
                    id=image.id,
                    ad_id=image.ad_id,
                    content_type=image.content_type,
                    size_bytes=image.size_bytes,
                    position=image.position,
                    original_filename=image.original_filename,
                )
                for image in ad.images
            ],
        )
        return AdView(
            ad=snapshot,
            is_owner=is_owner,
            can_edit=can_manage,
            can_delete=can_manage,
            can_moderate=is_staff and not ad.deleted_at,
        )

    @staticmethod
    def _is_staff(user: User | None) -> bool:
        return user is not None and user.role == UserRole.STAFF

    @staticmethod
    def _validate_price(price_minor: int) -> None:
        if price_minor < 0:
            raise InvalidAdPriceError

    @staticmethod
    def _validate_contacts(contacts: str) -> None:
        if not contacts.strip():
            raise InvalidAdContactsError

    @staticmethod
    def _normalize_filename(filename: str) -> str:
        normalized = filename.replace("\\", "/").rsplit("/", 1)[-1].strip()
        return (normalized or "image")[:256]
