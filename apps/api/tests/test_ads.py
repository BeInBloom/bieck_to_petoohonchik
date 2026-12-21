import asyncio
import json
from datetime import datetime, timezone
from io import BytesIO
from unittest.mock import AsyncMock

import pytest
from litestar.testing import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.domain import Ad, Category, User, UserRole
from app.domain.ad import AdImage
from app.domain.comment import Comment


def _make_png_content() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (2, 2), color=(120, 40, 30)).save(buffer, format="PNG")
    return buffer.getvalue()


def _seed_user(*, email: str = "user@example.com") -> User:
    return User(
        email=email,
        display_name="User",
        password_hash="hashed-password",
    )


def _register_user(
    client: TestClient,
    *,
    email: str = "user@example.com",
    display_name: str = "User",
    password: str = "secret-password",
) -> None:
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "display_name": display_name,
            "password": password,
        },
    )

    assert response.status_code == 201


def _seed_category(
    db_session_factory: async_sessionmaker[AsyncSession],
    *,
    name: str = "Dogs",
    slug: str = "dogs",
) -> None:
    async def run_test() -> None:
        async with db_session_factory() as session:
            session.add(Category(name=name, slug=slug))
            await session.commit()

    asyncio.run(run_test())


def _count_ads(db_session_factory: async_sessionmaker[AsyncSession]) -> int:
    async def run_test() -> int:
        async with db_session_factory() as session:
            result = await session.execute(select(func.count()).select_from(Ad))
            return result.scalar_one()

    return asyncio.run(run_test())


def test_get_ad_returns_ad(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def seed_ad() -> None:
        async with db_session_factory() as session:
            user = _seed_user()
            category = Category(name="Dogs", slug="dogs")
            session.add_all([user, category])
            await session.flush()

            session.add(
                Ad(
                    title="Puppy",
                    description="Healthy puppy",
                    price_minor=150_000,
                    category_id=category.id,
                    contacts="@owner",
                    owner_id=user.id,
                )
            )
            await session.commit()

    asyncio.run(seed_ad())

    response = client.get("/ads/1")

    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert response.json()["title"] == "Puppy"
    assert response.json()["description"] == "Healthy puppy"
    assert response.json()["price_minor"] == 150_000
    assert response.json()["category_id"] == 1
    assert "published_at" not in response.json()
    assert response.json()["deleted_at"] is None
    assert response.json()["created_at"] is not None
    assert response.json()["updated_at"] is not None


def test_get_ad_returns_404_when_ad_not_found(client: TestClient) -> None:
    response = client.get("/ads/999")

    assert response.status_code == 404


def test_get_ad_returns_404_when_ad_is_soft_deleted(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def seed_deleted_ad() -> None:
        async with db_session_factory() as session:
            user = _seed_user()
            category = Category(name="Dogs", slug="dogs")
            session.add_all([user, category])
            await session.flush()

            session.add(
                Ad(
                    title="Hidden puppy",
                    description="Should not be visible",
                    price_minor=90_000,
                    category_id=category.id,
                    deleted_at=datetime.now(timezone.utc),
                    contacts="@owner",
                    owner_id=user.id,
                )
            )
            await session.commit()

    asyncio.run(seed_deleted_ad())

    response = client.get("/ads/1")

    assert response.status_code == 404


def test_list_ads_returns_paginated_items(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def seed_ads() -> None:
        async with db_session_factory() as session:
            user = _seed_user()
            category = Category(name="Dogs", slug="dogs")
            session.add_all([user, category])
            await session.flush()

            session.add_all(
                [
                    Ad(
                        title="First ad",
                        description="First description",
                        price_minor=100_000,
                        category_id=category.id,
                        contacts="@owner",
                        owner_id=user.id,
                    ),
                    Ad(
                        title="Second ad",
                        description="Second description",
                        price_minor=200_000,
                        category_id=category.id,
                        contacts="@owner",
                        owner_id=user.id,
                    ),
                    Ad(
                        title="Deleted ad",
                        description="Should not be listed",
                        price_minor=300_000,
                        category_id=category.id,
                        deleted_at=datetime.now(timezone.utc),
                        contacts="@owner",
                        owner_id=user.id,
                    ),
                ]
            )
            await session.commit()

    asyncio.run(seed_ads())

    response = client.get("/ads?limit=1&offset=0")

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert response.json()["limit"] == 1
    assert response.json()["offset"] == 0
    assert [item["title"] for item in response.json()["items"]] == ["Second ad"]


def test_list_ads_respects_offset(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def seed_ads() -> None:
        async with db_session_factory() as session:
            user = _seed_user()
            category = Category(name="Dogs", slug="dogs")
            session.add_all([user, category])
            await session.flush()

            session.add_all(
                [
                    Ad(
                        title="First ad",
                        description="First description",
                        price_minor=100_000,
                        category_id=category.id,
                        contacts="@owner",
                        owner_id=user.id,
                    ),
                    Ad(
                        title="Second ad",
                        description="Second description",
                        price_minor=200_000,
                        category_id=category.id,
                        contacts="@owner",
                        owner_id=user.id,
                    ),
                ]
            )
            await session.commit()

    asyncio.run(seed_ads())

    response = client.get("/ads?limit=1&offset=1")

    assert response.status_code == 200
    assert response.json()["total"] == 2
    assert response.json()["limit"] == 1
    assert response.json()["offset"] == 1
    assert [item["title"] for item in response.json()["items"]] == ["First ad"]


def test_post_ad_creates_ad(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _seed_category(db_session_factory)
    _register_user(client)

    response = client.post(
        "/ads",
        json={
            "title": "Puppy",
            "description": "Healthy puppy",
            "price_minor": 150_000,
            "contacts": "@owner",
            "category_id": 1,
        },
    )

    assert response.status_code == 201
    assert response.json() == {"status": "ok", "id": 1}

    get_response = client.get("/ads/1")

    assert get_response.status_code == 200
    assert get_response.json()["title"] == "Puppy"
    assert get_response.json()["description"] == "Healthy puppy"
    assert get_response.json()["price_minor"] == 150_000
    assert get_response.json()["category_id"] == 1


def test_post_ad_persists_authenticated_user_as_owner(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _seed_category(db_session_factory)
    _register_user(client, email="owner@example.com", display_name="Owner")

    response = client.post(
        "/ads",
        json={
            "title": "Puppy",
            "description": "Healthy puppy",
            "price_minor": 150_000,
            "contacts": "@owner",
            "category_id": 1,
        },
    )

    assert response.status_code == 201

    async def load_ad_and_owner() -> tuple[Ad | None, User | None]:
        async with db_session_factory() as session:
            created_ad = await session.get(Ad, response.json()["id"])
            owner = await session.scalar(select(User).where(User.email == "owner@example.com"))
            return created_ad, owner

    created_ad, owner = asyncio.run(load_ad_and_owner())

    assert created_ad is not None
    assert owner is not None
    assert created_ad.owner_id == owner.id


def test_post_ad_returns_401_when_user_is_not_authenticated(client: TestClient) -> None:
    response = client.post(
        "/ads",
        json={
            "title": "Puppy",
            "description": "Healthy puppy",
            "price_minor": 150_000,
            "contacts": "@owner",
            "category_id": 1,
        },
    )

    assert response.status_code == 401


def test_post_ad_returns_404_when_category_not_found(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _register_user(client)

    response = client.post(
        "/ads",
        json={
            "title": "Puppy",
            "description": "Healthy puppy",
            "contacts": "@owner",
            "price_minor": 150_000,
            "category_id": 999,
        },
    )

    assert response.status_code == 404
    assert _count_ads(db_session_factory) == 0


def test_deactivated_user_loses_access_to_protected_routes(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _register_user(client)
    _seed_category(db_session_factory)

    async def deactivate_user() -> None:
        async with db_session_factory.begin() as session:
            user = await session.scalar(select(User))
            assert user is not None
            user.is_active = False

    asyncio.run(deactivate_user())

    assert client.get("/auth/me").status_code == 401
    response = client.post(
        "/ads",
        json={
            "title": "Puppy",
            "description": "Healthy puppy",
            "contacts": "@owner",
            "price_minor": 1,
            "category_id": 1,
        },
    )
    assert response.status_code == 401
    assert _count_ads(db_session_factory) == 0


def test_ad_queries_reject_overflow(client: TestClient) -> None:
    overflow = 2**63
    assert client.get(f"/ads?offset={overflow}").status_code == 400
    assert client.get(f"/ads/{overflow}").status_code == 400
    assert client.get(f"/ads?offset={overflow - 1}").status_code == 200
    assert client.get(f"/ads/{overflow - 1}").status_code == 404


def test_create_ad_rejects_overflow(client: TestClient, db_session_factory) -> None:
    _register_user(client)
    _seed_category(db_session_factory)
    data = {
        "title": "Puppy",
        "description": "Healthy puppy",
        "contacts": "@owner",
        "price_minor": 1,
        "category_id": 1,
    }
    for key in ("price_minor", "category_id"):
        assert client.post("/ads", json={**data, key: 2**63}).status_code == 400
    assert client.post("/ads", json={**data, "price_minor": 2**63 - 1}).status_code == 201


def _create_ad(client: TestClient) -> int:
    response = client.post(
        "/ads",
        json={
            "title": "Puppy",
            "description": "Healthy puppy",
            "contacts": "@owner",
            "price_minor": 150_000,
            "category_id": 1,
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def _register_staff(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _register_user(client, email="staff@example.com", display_name="Staff")

    async def make_staff() -> None:
        async with db_session_factory.begin() as session:
            user = await session.scalar(select(User).where(User.email == "staff@example.com"))
            assert user is not None
            user.role = UserRole.STAFF

    asyncio.run(make_staff())


def test_patch_ad_returns_serialized_updated_ad_after_database_commit(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _seed_category(db_session_factory)
    _register_user(client)
    ad_id = _create_ad(client)

    response = client.patch(
        f"/ads/{ad_id}",
        json={"title": "Updated puppy", "contacts": "updated@example.com"},
    )

    assert response.status_code == 200
    assert response.json()["id"] == ad_id
    assert response.json()["title"] == "Updated puppy"
    assert response.json()["contacts"] == "updated@example.com"
    assert response.json()["description"] == "Healthy puppy"
    assert response.json()["images"] == []


def test_hide_ad_returns_serialized_staff_hidden_ad_after_database_commit(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _seed_category(db_session_factory)
    _register_user(client)
    ad_id = _create_ad(client)
    _register_staff(client, db_session_factory)

    response = client.post(f"/ads/{ad_id}/hide")

    assert response.status_code == 200
    assert response.json()["id"] == ad_id
    assert response.json()["hidden_at"] is not None
    assert response.json()["title"] == "Puppy"
    assert response.json()["can_moderate"] is True


def test_unhide_ad_returns_serialized_visible_ad_after_database_commit(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _seed_category(db_session_factory)
    _register_user(client)
    ad_id = _create_ad(client)
    _register_staff(client, db_session_factory)
    hidden_response = client.post(f"/ads/{ad_id}/hide")
    assert hidden_response.status_code == 200

    response = client.post(f"/ads/{ad_id}/unhide")

    assert response.status_code == 200
    assert response.json()["id"] == ad_id
    assert response.json()["hidden_at"] is None
    assert response.json()["title"] == "Puppy"
    assert response.json()["can_moderate"] is True


@pytest.mark.parametrize(("image_count", "expected_status"), [(10, 200), (11, 400)])
def test_image_upload_enforces_ten_image_limit(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    image_count: int,
    expected_status: int,
) -> None:
    _seed_category(db_session_factory)
    _register_user(client)
    ad_id = _create_ad(client)
    png_content = _make_png_content()

    response = client.post(
        f"/ads/{ad_id}/images",
        files=[
            ("data", (f"{index}.png", png_content, "image/png")) for index in range(image_count)
        ],
    )

    assert response.status_code == expected_status
    images = client.get(f"/ads/{ad_id}").json()["images"]
    assert [image["position"] for image in images] == (
        list(range(10)) if expected_status == 200 else []
    )


def test_delete_image_normalizes_and_reorders_remaining_images_and_cleans_storage(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    test_settings: Settings,
) -> None:
    _seed_category(db_session_factory)
    _register_user(client)
    ad_id = _create_ad(client)
    png_content = _make_png_content()
    upload_response = client.post(
        f"/ads/{ad_id}/images",
        files=[
            ("data", (f"{name}.png", png_content, "image/png"))
            for name in ("first", "second", "third")
        ],
    )
    assert upload_response.status_code == 200
    uploaded_images = upload_response.json()["images"]
    assert [image["position"] for image in uploaded_images] == [0, 1, 2]
    image_ids = [image["id"] for image in uploaded_images]

    async def get_storage_keys() -> dict[int, str]:
        async with db_session_factory() as session:
            result = await session.execute(select(AdImage).where(AdImage.ad_id == ad_id))
            return {image.id: image.storage_key for image in result.scalars()}

    storage_keys = asyncio.run(get_storage_keys())
    media_paths = {
        image_id: test_settings.media_root / storage_key
        for image_id, storage_key in storage_keys.items()
    }
    deleted_id = image_ids[1]

    try:
        delete_response = client.delete(f"/ads/{ad_id}/images/{deleted_id}")

        assert delete_response.status_code == 204
        assert not media_paths[deleted_id].exists()
        assert media_paths[image_ids[0]].is_file()
        assert media_paths[image_ids[2]].is_file()
        assert client.get(f"/ads/{ad_id}/images/{deleted_id}/content").status_code == 404

        ad_response = client.get(f"/ads/{ad_id}")
        assert ad_response.status_code == 200
        remaining_images = ad_response.json()["images"]
        assert [image["id"] for image in remaining_images] == [image_ids[0], image_ids[2]]
        assert [image["position"] for image in remaining_images] == [0, 1]

        reordered_ids = [image_ids[2], image_ids[0]]
        reorder_response = client.put(
            f"/ads/{ad_id}/images/order",
            json={"image_ids": reordered_ids},
        )
        assert reorder_response.status_code == 200
        assert [image["id"] for image in reorder_response.json()["images"]] == reordered_ids
        assert [image["position"] for image in reorder_response.json()["images"]] == [0, 1]
    finally:
        for path in media_paths.values():
            path.unlink(missing_ok=True)


def test_delete_ad_removes_ad_from_own_list_and_public_get(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _seed_category(db_session_factory)
    _register_user(client)
    ad_id = _create_ad(client)

    delete_response = client.delete(f"/ads/{ad_id}")

    assert delete_response.status_code == 204
    own_response = client.get("/ads/mine")
    assert own_response.status_code == 200
    assert own_response.json()["total"] == 0
    assert own_response.json()["items"] == []
    assert client.get(f"/ads/{ad_id}").status_code == 404


def _edit_files(original: list[int], order: list[int], deleted: list[int], *uploads: bytes):
    payload = {
        "title": "Changed",
        "description": "Updated description",
        "contacts": "@changed",
        "price_minor": 200,
        "category_id": 1,
        "original_image_ids": original,
        "image_order": order,
        "deleted_image_ids": deleted,
    }
    return [
        ("payload", (None, json.dumps(payload))),
        *(("images", (f"{i}.png", content, "image/png")) for i, content in enumerate(uploads)),
    ]


def test_put_ad_rejects_stale_membership_order_and_implicit_deletion(client, db_session_factory):
    _seed_category(db_session_factory)
    _register_user(client)
    path = f"/ads/{_create_ad(client)}"
    png = _make_png_content()
    current = client.post(
        f"{path}/images", files=[("data", ("photo.png", png, "image/png"))] * 2
    ).json()
    ids = [image["id"] for image in current["images"]]
    assert client.put(path, files=_edit_files([], [], [])).status_code == 409
    assert client.put(path, files=_edit_files(ids[::-1], ids, [])).status_code == 409
    assert client.put(path, files=_edit_files(ids, ids[:1], [])).status_code == 400
    assert client.get(path).json() == current

    result = client.put(path, files=_edit_files(ids, ids[1:], ids[:1], png, png))
    assert result.status_code == 200
    updated = result.json()
    assert updated["title"] == "Changed"
    assert updated["images"][0]["id"] == ids[1]
    assert [i["original_filename"] for i in updated["images"]] == ["photo.png", "0.png", "1.png"]
    assert client.get(current["images"][0]["url"]).status_code == 404
    assert client.get(path).json() == updated
    assert client.put(path, files=_edit_files(ids, [], ids)).status_code == 409


@pytest.mark.parametrize("write_error", [False, True])
def test_put_ad_failure_preserves_fields_gallery_and_files(
    client, db_session_factory, test_settings, monkeypatch, write_error
):
    from app.services.ad_image_storage import LocalAdImageStorage

    _seed_category(db_session_factory)
    _register_user(client)
    path = f"/ads/{_create_ad(client)}"
    png = _make_png_content()
    current = client.post(f"{path}/images", files={"data": ("old.png", png, "image/png")}).json()
    ids = [current["images"][0]["id"]]
    old_files = list(test_settings.media_root.rglob("*.png"))
    if write_error:
        save = LocalAdImageStorage.save

        def fail_second_write(storage, **kwargs):
            if len(list(test_settings.media_root.rglob("*.png"))) > 1:
                raise OSError("disk full")
            save(storage, **kwargs)

        monkeypatch.setattr(LocalAdImageStorage, "save", fail_second_write)
    result = client.put(path, files=_edit_files(ids, [], ids, png, png if write_error else b"bad"))
    assert result.status_code == (500 if write_error else 400)
    assert client.get(path).json() == current
    assert list(test_settings.media_root.rglob("*.png")) == old_files
    assert client.get(current["images"][0]["url"]).content == png


def test_put_ad_failed_commit_rolls_back_gallery_and_ad(
    client, db_session_factory, test_settings, monkeypatch
):
    _seed_category(db_session_factory)
    _register_user(client)
    path = f"/ads/{_create_ad(client)}"
    png = _make_png_content()
    current = client.post(f"{path}/images", files={"data": ("old.png", png, "image/png")}).json()
    ids = [current["images"][0]["id"]]
    old_files = list(test_settings.media_root.rglob("*.png"))
    with monkeypatch.context() as patch:
        patch.setattr(AsyncSession, "commit", AsyncMock(side_effect=RuntimeError("commit failed")))
        response = client.put(path, files=_edit_files(ids, [], ids, png))
    assert response.status_code == 500
    assert client.get(path).json() == current
    assert list(test_settings.media_root.rglob("*.png")) == old_files


def test_comment_commit_failure_returns_500_and_rolls_back(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _seed_category(db_session_factory)
    _register_user(client)
    ad_id = _create_ad(client)

    with monkeypatch.context() as patch:
        patch.setattr(
            AsyncSession,
            "commit",
            AsyncMock(side_effect=RuntimeError("commit failed")),
        )
        response = client.post(
            f"/ads/{ad_id}/comments",
            json={"content": "Will roll back"},
        )

    assert response.status_code == 500

    async def check_rollback() -> None:
        async with db_session_factory() as session:
            comment = await session.scalar(select(Comment).where(Comment.ad_id == ad_id))
            assert comment is None

    asyncio.run(check_rollback())


def test_comment_access_across_ad_states_and_roles(client, db_session_factory):
    _seed_category(db_session_factory)
    _register_user(client)
    path = f"/ads/{_create_ad(client)}"
    comments = f"{path}/comments"
    owner = client.cookies["session"]
    _register_user(client, email="other@example.com")
    other = client.cookies["session"]
    _register_staff(client, db_session_factory)
    staff = client.cookies["session"]
    hidden_id = client.post(comments, json={"content": "moderated"}).json()["id"]
    assert client.patch(f"/staff/comments/{hidden_id}", json={"hidden": True}).status_code == 200

    def check_access(state: str):
        for role, session in (
            ("guest", None),
            ("other", other),
            ("owner", owner),
            ("staff", staff),
        ):
            client.cookies.clear()
            if session:
                client.cookies.set("session", session)
            response = client.get(comments)
            readable = state == "active" or (state == "hidden" and role in {"owner", "staff"})
            assert response.status_code == (200 if readable else 404)
            if readable:
                assert "moderated" not in [item["content"] for item in response.json()]
                if state == "hidden":
                    assert len(response.json()) == 3
            posted = client.post(comments, json={"content": role})
            if role == "guest":
                assert posted.status_code == 401
            else:
                assert posted.status_code == (201 if state == "active" else 404)

    check_access("active")
    assert client.post(f"{path}/hide").status_code == 200
    check_access("hidden")
    assert client.post(f"{path}/unhide").status_code == 200
    check_access("active")
    assert client.delete(path).status_code == 204
    check_access("deleted")
    assert len(client.get("/staff/comments").json()) == 7


def test_invalid_ad_input_never_persists_on_create_patch_or_multipart_put(
    client: TestClient, db_session_factory: async_sessionmaker[AsyncSession]
) -> None:
    _seed_category(db_session_factory)
    _register_user(client)
    path = f"/ads/{_create_ad(client)}"
    original = client.get(path).json()
    fields = {
        "title": "Changed",
        "description": "New",
        "contacts": "@new",
        "price_minor": 200,
        "category_id": 1,
    }
    gallery = {"original_image_ids": [], "image_order": [], "deleted_image_ids": []}
    for key, value in (
        ("title", ""),
        ("description", " "),
        ("contacts", "\x1c"),
        ("title", "\x1f"),
        ("description", "text\x00"),
        ("contacts", "a\x07b"),
        ("price_minor", -1),
        ("price_minor", 2**63),
        ("category_id", 0),
        ("category_id", 2**63),
    ):
        data = {**fields, key: value}
        assert client.post("/ads", json=data).status_code == 400
        assert client.patch(path, json=data).status_code == 400
        files = {"payload": (None, json.dumps({**data, **gallery}))}
        assert client.put(path, files=files).status_code == 400

    assert _count_ads(db_session_factory) == 1
    assert client.get(path).json() == original


def test_owner_cannot_moderate_own_ad(client: TestClient, db_session_factory) -> None:
    _seed_category(db_session_factory)
    _register_user(client)
    path = f"/ads/{_create_ad(client)}"
    response = client.post(f"{path}/hide")
    assert response.status_code == 403
    assert response.json()["detail"] == "permission denied"
    assert client.get(path).json()["hidden_at"] is None
