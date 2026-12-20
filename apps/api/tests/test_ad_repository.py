import asyncio
from collections.abc import Generator
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image
from scripts.test_database import temporary_database
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.base import Base
from app.db.engine import create_database_engine
from app.domain import Ad, Category, User
from app.repositories.ad_repository import AdRepository
from app.repositories.category_repository import CategoryRepository
from app.services.ad_image_storage import LocalAdImageStorage
from app.services.ad_service import AdService
from app.services.models import AdImageUpload


@pytest.fixture()
def isolated_session_factory() -> Generator[async_sessionmaker[AsyncSession], None, None]:
    with temporary_database() as database_url:
        engine = create_database_engine(database_url)

        async def create_schema() -> None:
            async with engine.begin() as connection:
                await connection.run_sync(
                    lambda sync_connection: Base.metadata.create_all(
                        sync_connection,
                        tables=[
                            Base.metadata.tables[table_name]
                            for table_name in ("user", "category", "ad", "ad_image")
                        ],
                    )
                )

        asyncio.run(create_schema())
        try:
            yield async_sessionmaker(engine, expire_on_commit=False)
        finally:
            asyncio.run(engine.dispose())


def test_catalog_search_combines_with_recursive_category_and_stable_pagination(
    isolated_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def seed_and_query() -> tuple[tuple[list[Ad], int], tuple[list[Ad], int], list[Ad]]:
        async with isolated_session_factory() as session:
            owner = User(
                email="owner@example.com",
                display_name="Owner",
                password_hash="hash",
            )
            parent = Category(name="Animals", slug="animals")
            child = Category(name="Dogs", slug="dogs", parent=parent)
            other = Category(name="Cars", slug="cars")
            session.add_all([owner, parent, child, other])
            await session.flush()

            created_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
            parent_ad = Ad(
                title="Puppy available",
                description="Kind animal",
                contacts="@owner",
                price_minor=100,
                category_id=parent.id,
                owner_id=owner.id,
                created_at=created_at,
            )
            child_ad = Ad(
                title="Kind animal",
                description="PUPPY in the description",
                contacts="@owner",
                price_minor=200,
                category_id=child.id,
                owner_id=owner.id,
                created_at=created_at,
            )
            other_ad = Ad(
                title="Puppy unrelated",
                description="Wrong category",
                contacts="@owner",
                price_minor=300,
                category_id=other.id,
                owner_id=owner.id,
            )
            hidden_ad = Ad(
                title="Puppy hidden",
                description="Hidden",
                contacts="@owner",
                price_minor=400,
                category_id=child.id,
                owner_id=owner.id,
                hidden_at=created_at,
            )
            deleted_ad = Ad(
                title="Puppy deleted",
                description="Deleted",
                contacts="@owner",
                price_minor=500,
                category_id=child.id,
                owner_id=owner.id,
                deleted_at=created_at,
            )
            literal_percent_ad = Ad(
                title="100% match",
                description="Literal percent",
                contacts="@owner",
                price_minor=600,
                category_id=child.id,
                owner_id=owner.id,
            )
            session.add_all(
                [parent_ad, child_ad, other_ad, hidden_ad, deleted_ad, literal_percent_ad]
            )
            await session.commit()

            repository = AdRepository(session)
            first_page = await repository.list_ads(1, 0, search="puppy", category_id=parent.id)
            second_page = await repository.list_ads(1, 1, search="puppy", category_id=parent.id)
            percent_items, _ = await repository.list_ads(10, 0, search="%")
            return first_page, second_page, percent_items

    first_page, second_page, percent_items = asyncio.run(seed_and_query())

    assert first_page[1] == 2
    assert [ad.title for ad in first_page[0]] == ["Kind animal"]
    assert second_page[1] == 2
    assert [ad.title for ad in second_page[0]] == ["Puppy available"]
    assert [ad.title for ad in percent_items] == ["100% match"]


def test_get_ad_controls_hidden_and_deleted_visibility(
    isolated_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def seed_and_query() -> tuple[Ad | None, Ad | None, Ad | None]:
        async with isolated_session_factory() as session:
            owner = User(
                email="owner@example.com",
                display_name="Owner",
                password_hash="hash",
            )
            category = Category(name="Dogs", slug="dogs")
            session.add_all([owner, category])
            await session.flush()
            deleted_at = datetime.now(timezone.utc)
            ad = Ad(
                title="Hidden",
                description="Hidden",
                contacts="@owner",
                price_minor=100,
                category_id=category.id,
                owner_id=owner.id,
                hidden_at=deleted_at,
                deleted_at=deleted_at,
            )
            session.add(ad)
            await session.commit()

            repository = AdRepository(session)
            public_ad = await repository.get_ad(ad.id)
            hidden_included = await repository.get_ad(ad.id, include_hidden=True)
            all_included = await repository.get_ad(ad.id, include_hidden=True, include_deleted=True)
            return public_ad, hidden_included, all_included

    public_ad, hidden_included, all_included = asyncio.run(seed_and_query())

    assert public_ad is None
    assert hidden_included is None
    assert all_included is not None


def make_png_content() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (2, 2), color=(120, 40, 30)).save(buffer, format="PNG")
    return buffer.getvalue()


async def seed_ad_with_image(
    session_factory: async_sessionmaker[AsyncSession],
    storage: LocalAdImageStorage,
) -> tuple[int, int, str]:
    async with session_factory() as session:
        owner = User(email="owner@example.com", display_name="Owner", password_hash="hash")
        category = Category(name="Dogs", slug="dogs")
        session.add_all([owner, category])
        await session.flush()
        ad = Ad(
            title="Puppy",
            description="Healthy puppy",
            contacts="@owner",
            price_minor=100,
            category_id=category.id,
            owner_id=owner.id,
        )
        session.add(ad)
        await session.flush()
        storage_key = f"ads/{ad.id}/old.png"
        repository = AdRepository(session)
        await repository.add_image(
            ad_id=ad.id,
            storage_key=storage_key,
            original_filename="old.png",
            content_type="image/png",
            size_bytes=20,
            position=0,
        )
        storage.save(storage_key=storage_key, content=b"old image")
        await session.commit()
        return owner.id, ad.id, storage_key


def test_delete_image_removes_old_file_only_after_successful_commit(
    isolated_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    async def run_test() -> None:
        storage = LocalAdImageStorage(tmp_path)
        owner_id, ad_id, storage_key = await seed_ad_with_image(isolated_session_factory, storage)
        old_path = tmp_path / storage_key

        async with isolated_session_factory() as session:
            owner = await session.get(User, owner_id)
            assert owner is not None
            service = AdService(AdRepository(session), CategoryRepository(session), storage)
            await service.delete_image(ad_id, 1, owner)

            assert old_path.exists()
            await session.commit()
            assert not old_path.exists()

    asyncio.run(run_test())


def test_replace_images_rolls_back_new_files_and_preserves_old_file_on_commit_failure(
    isolated_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Path,
) -> None:
    async def run_test() -> None:
        storage = LocalAdImageStorage(tmp_path)
        owner_id, ad_id, old_storage_key = await seed_ad_with_image(
            isolated_session_factory, storage
        )
        old_path = tmp_path / old_storage_key

        async with isolated_session_factory() as session:
            owner = await session.get(User, owner_id)
            assert owner is not None
            repository = AdRepository(session)
            service = AdService(repository, CategoryRepository(session), storage)
            await service.replace_images(
                ad_id,
                owner,
                [
                    AdImageUpload(
                        filename="new.png",
                        content_type="image/png",
                        content=make_png_content(),
                    )
                ],
            )
            new_files = [
                path for path in (tmp_path / "ads" / str(ad_id)).iterdir() if path != old_path
            ]
            assert len(new_files) == 1

            def fail_commit(_: object) -> None:
                raise RuntimeError("injected commit failure")

            event.listen(session.sync_session, "before_commit", fail_commit, once=True)
            with pytest.raises(RuntimeError, match="injected commit failure"):
                await session.commit()
            await session.rollback()

            assert old_path.exists()
            assert not new_files[0].exists()
            remaining_images = await repository.list_images(ad_id)
            assert [image.storage_key for image in remaining_images] == [old_storage_key]

    asyncio.run(run_test())


@pytest.mark.asyncio
async def test_concurrent_edits_from_one_gallery_cannot_both_replace_it(
    isolated_session_factory, tmp_path
):
    from app.services.ad_exceptions import AdGalleryConflictError
    from app.services.models import AdChanges, AdGalleryChanges

    storage = LocalAdImageStorage(tmp_path)
    owner_id, ad_id, _ = await seed_ad_with_image(isolated_session_factory, storage)
    barrier = asyncio.Barrier(2)

    async def edit(title):
        async with isolated_session_factory.begin() as session:
            owner = await session.get(User, owner_id)
            assert owner is not None
            service = AdService(AdRepository(session), CategoryRepository(session), storage)
            await barrier.wait()
            try:
                await service.edit_ad(
                    ad_id,
                    owner,
                    AdChanges(title=title),
                    AdGalleryChanges(original_image_ids=[1], image_order=[], deleted_image_ids=[1]),
                    [AdImageUpload(f"{title}.png", "image/png", make_png_content())],
                )
            except AdGalleryConflictError:
                return None
            return title

    async with asyncio.timeout(10):
        results = await asyncio.gather(edit("first"), edit("second"))
    assert results.count(None) == 1
    async with isolated_session_factory() as session:
        ad = await session.get(Ad, ad_id)
        assert ad is not None and ad.title in results
        assert [i.original_filename for i in ad.images] == [f"{ad.title}.png"]
        assert list(tmp_path.rglob("*.png")) == [tmp_path / ad.images[0].storage_key]
