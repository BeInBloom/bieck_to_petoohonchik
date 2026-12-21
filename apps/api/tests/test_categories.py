import asyncio
from unittest.mock import AsyncMock

import pytest
from litestar.testing import TestClient
from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain import Category, User, UserRole


def test_list_categories_returns_empty_list(client: TestClient) -> None:
    response = client.get("/categories")

    assert response.status_code == 200
    assert response.json() == []


def test_list_categories_returns_categories(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def seed_categories() -> None:
        async with db_session_factory() as session:
            session.add_all(
                [
                    Category(name="Dogs", slug="dogs"),
                    Category(name="Cats", slug="cats"),
                ]
            )
            await session.commit()

    asyncio.run(seed_categories())

    response = client.get("/categories")

    assert response.status_code == 200
    assert response.json() == [
        {"id": 2, "name": "Cats", "slug": "cats", "parent_id": None},
        {"id": 1, "name": "Dogs", "slug": "dogs", "parent_id": None},
    ]


def test_get_category_returns_category(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async def seed_category() -> None:
        async with db_session_factory() as session:
            session.add(Category(name="Dogs", slug="dogs"))
            await session.commit()

    asyncio.run(seed_category())

    response = client.get("/categories/dogs")

    assert response.status_code == 200
    assert response.json() == {
        "id": 1,
        "name": "Dogs",
        "slug": "dogs",
        "parent_id": None,
    }


def test_get_category_returns_404_when_category_not_found(client: TestClient) -> None:
    response = client.get("/categories/missing")

    assert response.status_code == 404


def _register_user(client: TestClient, *, email: str = "user@example.com") -> None:
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "display_name": "User",
            "password": "secret-password",
        },
    )

    assert response.status_code == 201


def _make_staff(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    *,
    email: str = "staff@example.com",
) -> None:
    _register_user(client, email=email)

    async def promote_user() -> None:
        async with db_session_factory() as session:
            await session.execute(
                update(User).where(User.email == email).values(role=UserRole.STAFF)
            )
            await session.commit()

    asyncio.run(promote_user())


def _create_category(
    client: TestClient,
    *,
    name: str = "Dogs",
    slug: str = "dogs",
    parent_id: int | None = None,
) -> dict:
    response = client.post(
        "/categories",
        json={"name": name, "slug": slug, "parent_id": parent_id},
    )

    assert response.status_code == 201
    return response.json()


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("post", "/categories", {"name": "Dogs", "slug": "dogs"}),
        ("put", "/categories/dogs", {"name": "Dogs", "slug": "dogs"}),
        ("delete", "/categories/dogs", None),
    ],
)
def test_staff_endpoints_return_401_for_guests(
    client: TestClient,
    method: str,
    path: str,
    payload: dict | None,
) -> None:
    response = client.request(method, path, json=payload)

    assert response.status_code == 401


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("post", "/categories", {"name": "Dogs", "slug": "dogs"}),
        ("put", "/categories/dogs", {"name": "Dogs", "slug": "dogs"}),
        ("delete", "/categories/dogs", None),
    ],
)
def test_staff_endpoints_return_403_for_regular_users(
    client: TestClient,
    method: str,
    path: str,
    payload: dict | None,
) -> None:
    _register_user(client)

    response = client.request(method, path, json=payload)

    assert response.status_code == 403
    assert response.json()["detail"] == "staff access required"


def test_staff_creates_root_and_child_categories(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _make_staff(client, db_session_factory)

    root = _create_category(client, name="Animals", slug="animals")
    child = _create_category(client, parent_id=root["id"])

    assert root == {"id": 1, "name": "Animals", "slug": "animals", "parent_id": None}
    assert child == {"id": 2, "name": "Dogs", "slug": "dogs", "parent_id": 1}
    assert client.get("/categories/dogs").status_code == 200


def test_create_category_commit_failure_returns_500_and_rolls_back(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _make_staff(client, db_session_factory)

    with monkeypatch.context() as patch:
        patch.setattr(
            AsyncSession,
            "commit",
            AsyncMock(side_effect=RuntimeError("commit failed")),
        )
        response = client.post(
            "/categories",
            json={"name": "Dogs", "slug": "dogs"},
        )

    assert response.status_code == 500

    async def check_rollback() -> None:
        async with db_session_factory() as session:
            category = await session.scalar(select(Category).where(Category.slug == "dogs"))
            assert category is None

    asyncio.run(check_rollback())


def test_create_category_returns_409_for_duplicate_slug(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _make_staff(client, db_session_factory)
    _create_category(client)

    response = client.post("/categories", json={"name": "Other dogs", "slug": "dogs"})

    assert response.status_code == 409
    assert response.json()["detail"] == "category slug already exists"


def test_create_category_returns_404_for_missing_parent(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _make_staff(client, db_session_factory)

    response = client.post(
        "/categories",
        json={"name": "Dogs", "slug": "dogs", "parent_id": 999},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "parent category not found"


def test_create_category_rejects_third_level(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _make_staff(client, db_session_factory)
    root = _create_category(client, name="Animals", slug="animals")
    child = _create_category(client, parent_id=root["id"])

    response = client.post(
        "/categories",
        json={"name": "Puppies", "slug": "puppies", "parent_id": child["id"]},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "categories support at most two levels"


def test_staff_updates_category_name_slug_and_parent(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _make_staff(client, db_session_factory)
    parent = _create_category(client, name="Animals", slug="animals")
    category = _create_category(client)

    response = client.put(
        f"/categories/{category['slug']}",
        json={"name": "Canines", "slug": "canines", "parent_id": parent["id"]},
    )

    assert response.status_code == 200
    assert response.json() == {
        "id": category["id"],
        "name": "Canines",
        "slug": "canines",
        "parent_id": parent["id"],
    }
    assert client.get("/categories/dogs").status_code == 404
    assert client.get("/categories/canines").status_code == 200


def test_update_category_returns_404_when_category_not_found(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _make_staff(client, db_session_factory)

    response = client.put(
        "/categories/missing",
        json={"name": "Dogs", "slug": "dogs"},
    )

    assert response.status_code == 404


def test_update_category_returns_409_for_duplicate_slug(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _make_staff(client, db_session_factory)
    _create_category(client)
    _create_category(client, name="Cats", slug="cats")

    response = client.put(
        "/categories/cats",
        json={"name": "Cats", "slug": "dogs"},
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "category slug already exists"
    assert client.get("/categories/cats").status_code == 200


def test_update_category_rejects_self_parent(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _make_staff(client, db_session_factory)
    category = _create_category(client)

    response = client.put(
        "/categories/dogs",
        json={"name": "Dogs", "slug": "dogs", "parent_id": category["id"]},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "category cannot be its own parent"


def test_update_category_rejects_cycles(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _make_staff(client, db_session_factory)
    root = _create_category(client, name="Animals", slug="animals")
    child = _create_category(client, parent_id=root["id"])

    response = client.put(
        "/categories/animals",
        json={"name": "Animals", "slug": "animals", "parent_id": child["id"]},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "category parent would create a cycle"


def test_update_category_rejects_moving_parent_with_children_to_second_level(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _make_staff(client, db_session_factory)
    root = _create_category(client, name="Animals", slug="animals")
    _create_category(client, parent_id=root["id"])
    other_root = _create_category(client, name="Plants", slug="plants")

    response = client.put(
        "/categories/animals",
        json={"name": "Animals", "slug": "animals", "parent_id": other_root["id"]},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "categories support at most two levels"


def test_staff_deletes_unused_category(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _make_staff(client, db_session_factory)
    _create_category(client)

    response = client.delete("/categories/dogs")

    assert response.status_code == 204
    assert client.get("/categories/dogs").status_code == 404


def test_delete_category_returns_404_when_category_not_found(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _make_staff(client, db_session_factory)

    response = client.delete("/categories/missing")

    assert response.status_code == 404


def test_delete_category_returns_409_when_category_has_children(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _make_staff(client, db_session_factory)
    root = _create_category(client, name="Animals", slug="animals")
    _create_category(client, parent_id=root["id"])

    response = client.delete("/categories/animals")

    assert response.status_code == 409
    assert response.json()["detail"] == "cannot delete category with children"
    assert client.get("/categories/animals").status_code == 200


def test_delete_category_returns_409_when_category_has_ads(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _make_staff(client, db_session_factory)
    category = _create_category(client)

    async def seed_ad() -> None:
        async with db_session_factory() as session:
            owner = User(
                email="owner@example.com",
                display_name="Owner",
                password_hash="hashed-password",
            )
            session.add(owner)
            await session.flush()
            await session.execute(
                text(
                    "INSERT INTO ad "
                    "(title, description, contacts, price_minor, category_id, owner_id) "
                    "VALUES (:title, :description, :contacts, :price_minor, "
                    ":category_id, :owner_id)"
                ),
                {
                    "title": "Puppy",
                    "description": "Healthy puppy",
                    "contacts": "@owner",
                    "price_minor": 150_000,
                    "category_id": category["id"],
                    "owner_id": owner.id,
                },
            )
            await session.commit()

    asyncio.run(seed_ad())

    response = client.delete("/categories/dogs")

    assert response.status_code == 409
    assert response.json()["detail"] == "cannot delete category with ads"
    assert client.get("/categories/dogs").status_code == 200


def test_category_slug_validation_applies_to_creation_and_editing(client, db_session_factory):
    _make_staff(client, db_session_factory)
    _create_category(client, slug="new")
    for slug in ("Dogs", "а", "a_b", "a/b", "-dogs", "dogs-", "a--b", " dogs ", "a" * 129):
        payload = {"name": "Dogs", "slug": slug}
        assert client.post("/categories", json=payload).status_code == 400
        assert client.put("/categories/new", json=payload).status_code == 400
    valid = {"name": "Dogs", "slug": "abc-123"}
    assert client.put("/categories/new", json=valid).status_code == 200


def test_category_name_is_stripped_at_http_and_service_boundaries(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _make_staff(client, db_session_factory)

    category = _create_category(client, name="  Dogs  ")

    assert category["name"] == "Dogs"


@pytest.mark.parametrize("name", ["", "   ", "a" * 129])
def test_category_name_validation_applies_to_creation_and_editing(
    client: TestClient,
    db_session_factory: async_sessionmaker[AsyncSession],
    name: str,
) -> None:
    _make_staff(client, db_session_factory)
    _create_category(client)

    payload = {"name": name, "slug": "dogs"}
    assert client.post("/categories", json=payload).status_code == 400
    assert client.put("/categories/dogs", json=payload).status_code == 400
