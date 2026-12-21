import asyncio
import logging
from abc import ABC, abstractmethod
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain import Actor, Ad, UserRole
from app.domain.ad import AdImage
from app.repositories.ad_repository import AdRepositoryContract
from app.repositories.category_repository import CategoryRepositoryContract
from app.services.ad_exceptions import (
    AdGalleryConflictError,
    AdNotFoundError,
    AdPermissionDeniedError,
    InvalidAdImageError,
)
from app.services.ad_image_storage import AdImageStorage
from app.services.ad_image_validation import MAX_AD_IMAGES, validate_image
from app.services.authorization import require_staff
from app.services.exceptions import CategoryNotFoundError
from app.services.models import (
    AdChanges,
    AdGalleryChanges,
    AdImageContent,
    AdImageSnapshot,
    AdImageUpload,
    AdSnapshot,
    AdsPage,
    AdView,
    CreateAdCommand,
)

_IMAGE_EXTENSIONS = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}


class AdServiceContract(ABC):
    @abstractmethod
    async def get_ad(self, id: int, viewer: Actor | None = None) -> AdView | None: ...

    @abstractmethod
    async def list_ads(
        self,
        limit: int,
        offset: int,
        *,
        viewer: Actor | None = None,
        search: str | None = None,
        category_id: int | None = None,
    ) -> AdsPage: ...

    @abstractmethod
    async def list_own_ads(self, limit: int, offset: int, owner: Actor) -> AdsPage: ...

    @abstractmethod
    async def create_ad(self, command: CreateAdCommand, *, actor: Actor) -> int: ...

    @abstractmethod
    async def update_ad(self, id: int, actor: Actor, changes: AdChanges) -> AdView: ...

    @abstractmethod
    async def edit_ad(
        self,
        id: int,
        actor: Actor,
        changes: AdChanges,
        gallery: AdGalleryChanges,
        uploads: list[AdImageUpload],
    ) -> AdView: ...

    @abstractmethod
    async def delete_ad(self, id: int, actor: Actor) -> None: ...

    @abstractmethod
    async def set_ad_hidden(self, id: int, actor: Actor, hidden: bool) -> AdView: ...

    @abstractmethod
    async def add_images(self, id: int, actor: Actor, uploads: list[AdImageUpload]) -> AdView: ...

    @abstractmethod
    async def replace_images(
        self, id: int, actor: Actor, uploads: list[AdImageUpload]
    ) -> AdView: ...

    @abstractmethod
    async def reorder_images(self, id: int, actor: Actor, image_ids: list[int]) -> AdView: ...

    @abstractmethod
    async def delete_image(self, id: int, image_id: int, actor: Actor) -> None: ...

    @abstractmethod
    async def get_image_content(
        self, id: int, image_id: int, viewer: Actor | None = None
    ) -> AdImageContent | None: ...


class AdService(AdServiceContract):
    def __init__(
        self,
        ad_repo: AdRepositoryContract,
        category_repo: CategoryRepositoryContract,
        image_storage: AdImageStorage,
        db_session: AsyncSession,
    ) -> None:
        self._ad_repo = ad_repo
        self._category_repo = category_repo
        self._image_storage = image_storage
        self._db_session = db_session

    async def get_ad(self, id: int, viewer: Actor | None = None) -> AdView | None:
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
        viewer: Actor | None = None,
        search: str | None = None,
        category_id: int | None = None,
    ) -> AdsPage:
        if (
            category_id is not None
            and await self._category_repo.get_category_by_id(category_id) is None
        ):
            raise CategoryNotFoundError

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

    async def list_own_ads(self, limit: int, offset: int, owner: Actor) -> AdsPage:
        items, total = await self._ad_repo.list_ads(
            limit,
            offset,
            owner_id=owner.user_id,
            include_hidden=True,
        )
        return AdsPage(
            items=[self._view(ad, owner) for ad in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def create_ad(self, command: CreateAdCommand, *, actor: Actor) -> int:
        await self._lock_category_for_ad(command.category_id)
        ad_id = await self._ad_repo.create_ad(
            title=command.title,
            description=command.description,
            contacts=command.contacts,
            price_minor=command.price_minor,
            category_id=command.category_id,
            owner_id=actor.user_id,
        )
        await self._db_session.commit()
        return ad_id

    async def update_ad(self, id: int, actor: Actor, changes: AdChanges) -> AdView:
        ad = await self._get_manageable_ad(id, actor)
        await self._validate_changes(changes)
        self._apply_changes(ad, changes)
        await self._ad_repo.save_ad(ad)
        await self._db_session.commit()
        return self._view(ad, actor)

    async def edit_ad(
        self,
        id: int,
        actor: Actor,
        changes: AdChanges,
        gallery: AdGalleryChanges,
        uploads: list[AdImageUpload],
    ) -> AdView:
        ad = await self._get_manageable_ad(id, actor)
        current_ids = tuple(image.id for image in ad.images)
        if current_ids != gallery.original_image_ids:
            raise AdGalleryConflictError
        if sorted(gallery.image_order + gallery.deleted_image_ids) != sorted(current_ids):
            raise InvalidAdImageError("each image must be retained or explicitly deleted")

        await self._validate_changes(changes)
        by_id = {image.id: image for image in ad.images}
        retained = [by_id[i] for i in gallery.image_order]
        removed = [by_id[i] for i in gallery.deleted_image_ids]
        try:
            added = await self._store_images(id, uploads, start_position=len(retained))
            self._apply_changes(ad, changes)
            for position, image in enumerate(retained):
                image.position = position
            ad.images = retained + added
            self._delete_files_after_commit([image.storage_key for image in removed])
            await self._ad_repo.save_ad(ad)
            await self._db_session.commit()
        except Exception:
            await self._db_session.rollback()
            raise
        return self._view(ad, actor)

    async def _validate_changes(self, changes: AdChanges) -> None:
        if changes.category_id is not None:
            await self._lock_category_for_ad(changes.category_id)

    @staticmethod
    def _apply_changes(ad: Ad, changes: AdChanges) -> None:
        for field in ("title", "description", "contacts", "price_minor", "category_id"):
            value = getattr(changes, field)
            if value is not None:
                setattr(ad, field, value)

    async def delete_ad(self, id: int, actor: Actor) -> None:
        ad = await self._get_manageable_ad(id, actor)
        ad.delete()
        await self._ad_repo.save_ad(ad)
        await self._db_session.commit()

    async def set_ad_hidden(self, id: int, actor: Actor, hidden: bool) -> AdView:
        require_staff(actor, message="permission denied")
        ad = await self._ad_repo.get_ad(id, include_hidden=True, for_update=True)
        if ad is None or not ad.can_moderate(actor):
            raise AdNotFoundError
        if hidden:
            ad.hide()
        else:
            ad.unhide()
        await self._ad_repo.save_ad(ad)
        await self._db_session.commit()
        return self._view(ad, actor)

    async def add_images(self, id: int, actor: Actor, uploads: list[AdImageUpload]) -> AdView:
        ad = await self._get_manageable_ad(id, actor)
        existing_images = await self._ad_repo.list_images(id)
        try:
            await self._store_images(id, uploads, start_position=len(existing_images))
            ad.images = await self._ad_repo.list_images(id)
            await self._db_session.commit()
        except Exception:
            await self._db_session.rollback()
            raise
        return self._view(ad, actor)

    async def replace_images(self, id: int, actor: Actor, uploads: list[AdImageUpload]) -> AdView:
        ad = await self._get_manageable_ad(id, actor)
        old_images = await self._ad_repo.list_images(id)
        try:
            await self._store_images(id, uploads, start_position=0)
            await self._ad_repo.delete_images(old_images)
            self._delete_files_after_commit([image.storage_key for image in old_images])
            ad.images = await self._ad_repo.list_images(id)
            await self._db_session.commit()
        except Exception:
            await self._db_session.rollback()
            raise
        return self._view(ad, actor)

    async def reorder_images(self, id: int, actor: Actor, image_ids: list[int]) -> AdView:
        ad = await self._get_manageable_ad(id, actor)
        images = await self._ad_repo.list_images(id)
        images_by_id = {image.id: image for image in images}
        if len(image_ids) != len(images) or set(image_ids) != set(images_by_id):
            raise InvalidAdImageError("image_ids must contain every ad image exactly once")

        ordered_images = [images_by_id[image_id] for image_id in image_ids]
        await self._ad_repo.save_image_order(ordered_images)
        ad.images = await self._ad_repo.list_images(id)
        await self._db_session.commit()
        return self._view(ad, actor)

    async def delete_image(self, id: int, image_id: int, actor: Actor) -> None:
        ad = await self._get_manageable_ad(id, actor)
        image = await self._ad_repo.get_image(ad_id=id, image_id=image_id)
        if image is None:
            raise AdNotFoundError("image not found")
        storage_key = image.storage_key
        if image in ad.images:
            ad.images.remove(image)
        await self._ad_repo.delete_images([image])

        remaining_images = await self._ad_repo.list_images(id)
        await self._ad_repo.save_image_order(remaining_images)
        ad.images = remaining_images
        self._delete_files_after_commit([storage_key])
        await self._db_session.commit()

    async def get_image_content(
        self, id: int, image_id: int, viewer: Actor | None = None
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

    async def _get_manageable_ad(self, id: int, actor: Actor) -> Ad:
        # Filter by ownership before taking a write lock on the matching row.
        owner_id = None if self._is_staff(actor) else actor.user_id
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

    async def _lock_category_for_ad(self, category_id: int) -> None:
        if await self._category_repo.get_category_for_ad(category_id) is None:
            raise CategoryNotFoundError

    def _view(self, ad: Ad, viewer: Actor | None) -> AdView:
        is_owner = viewer is not None and ad.owner_id == viewer.user_id
        can_manage = ad.can_manage(viewer)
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
            hidden_at=ad.hidden_at,
            deleted_at=ad.deleted_at,
            images=tuple(
                AdImageSnapshot(
                    id=image.id,
                    ad_id=image.ad_id,
                    content_type=image.content_type,
                    size_bytes=image.size_bytes,
                    position=image.position,
                    original_filename=image.original_filename,
                )
                for image in ad.images
            ),
        )
        return AdView(
            ad=snapshot,
            is_owner=is_owner,
            can_edit=can_manage,
            can_delete=can_manage,
            can_moderate=ad.can_moderate(viewer),
        )

    @staticmethod
    def _is_staff(actor: Actor | None) -> bool:
        return actor is not None and actor.role == UserRole.STAFF

    @staticmethod
    def _normalize_filename(filename: str) -> str:
        normalized = filename.replace("\\", "/").rsplit("/", 1)[-1].strip()
        return (normalized or "image")[:256]
