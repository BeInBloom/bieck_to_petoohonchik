from datetime import datetime, timezone
from io import BytesIO
from unittest.mock import AsyncMock

import pytest
from litestar import Litestar
from litestar.di import Provide
from litestar.testing import TestClient
from PIL import Image

from app.domain import Actor, UserRole
from app.http.ad_upload_limit import MAX_AD_REQUEST_BODY_SIZE, AdImageRequestBodyLimitMiddleware
from app.http.controllers.ad import AdsController
from app.http.schemas.ad import MAX_INT64
from app.http.service_exception_mapper import handle_service_error
from app.services.ad_exceptions import AdPermissionDeniedError, InvalidAdImageError
from app.services.ad_service import AdServiceContract
from app.services.exceptions import ServiceError
from app.services.models import (
    AdChanges,
    AdImageContent,
    AdImageSnapshot,
    AdSnapshot,
    AdsPage,
    AdView,
    CreateAdCommand,
)


def make_png_content() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (2, 2), color=(120, 40, 30)).save(buffer, format="PNG")
    return buffer.getvalue()


PNG_CONTENT = make_png_content()


def make_actor(*, id: int = 23, role: UserRole = UserRole.USER) -> Actor:
    return Actor(user_id=id, role=role)


def make_view(*, with_image: bool = False) -> AdView:
    now = datetime.now(timezone.utc)
    images = (
        (
            AdImageSnapshot(
                id=41,
                ad_id=17,
                original_filename="puppy.png",
                content_type="image/png",
                size_bytes=len(PNG_CONTENT),
                position=0,
            ),
        )
        if with_image
        else ()
    )
    ad = AdSnapshot(
        id=17,
        title="Puppy",
        description="Healthy puppy",
        contacts="@owner",
        price_minor=150_000,
        category_id=5,
        owner_id=23,
        created_at=now,
        updated_at=now,
        hidden_at=None,
        deleted_at=None,
        images=images,
    )
    return AdView(ad=ad, is_owner=True, can_edit=True, can_delete=True)


def make_client(service: AsyncMock, actor: Actor | None = None) -> TestClient:
    current_actor = actor or make_actor()
    app = Litestar(
        route_handlers=[AdsController],
        dependencies={
            "ad_service": Provide(lambda: service, sync_to_thread=False),
            "current_actor": Provide(lambda: current_actor, sync_to_thread=False),
            "required_actor": Provide(lambda: current_actor, sync_to_thread=False),
        },
        middleware=[AdImageRequestBodyLimitMiddleware],
        exception_handlers={ServiceError: handle_service_error},
    )
    return TestClient(app)


@pytest.fixture()
def ad_service() -> AsyncMock:
    return AsyncMock(spec=AdServiceContract)


def test_list_ads_passes_filters_and_returns_contacts_images_and_permissions(
    ad_service: AsyncMock,
) -> None:
    view = make_view(with_image=True)
    ad_service.list_ads.return_value = AdsPage(items=[view], total=1, limit=10, offset=0)

    with make_client(ad_service) as client:
        response = client.get("/ads?limit=10&search=puppy&category_id=5")

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["contacts"] == "@owner"
    assert item["is_owner"] is True
    assert item["can_edit"] is True
    assert item["images"] == [
        {
            "id": 41,
            "url": "/ads/17/images/41/content",
            "content_type": "image/png",
            "size_bytes": len(PNG_CONTENT),
            "position": 0,
            "original_filename": "puppy.png",
        }
    ]
    call = ad_service.list_ads.await_args
    assert call.args == (10, 0)
    assert call.kwargs["viewer"].user_id == 23
    assert call.kwargs["search"] == "puppy"
    assert call.kwargs["category_id"] == 5


def test_list_own_ads_uses_authenticated_owner(ad_service: AsyncMock) -> None:
    ad_service.list_own_ads.return_value = AdsPage(items=[make_view()], total=1, limit=20, offset=0)

    with make_client(ad_service) as client:
        response = client.get("/ads/mine")

    assert response.status_code == 200
    owner = ad_service.list_own_ads.await_args.args[2]
    assert owner.user_id == 23
    ad_service.list_own_ads.assert_awaited_once_with(20, 0, owner)


@pytest.mark.parametrize("path", ["/ads", "/ads/mine"])
@pytest.mark.parametrize(
    ("query", "expected_status"),
    [
        ("limit=0", 400),
        ("limit=1", 200),
        ("limit=100", 200),
        ("limit=101", 400),
        ("offset=-1", 400),
        ("offset=0", 200),
        (f"offset={MAX_INT64}", 200),
        (f"offset={MAX_INT64 + 1}", 400),
    ],
)
def test_pagination_boundaries(
    ad_service: AsyncMock,
    path: str,
    query: str,
    expected_status: int,
) -> None:
    async def page(limit: int, offset: int, *args, **kwargs) -> AdsPage:
        return AdsPage(items=[], total=0, limit=limit, offset=offset)

    ad_service.list_ads.side_effect = page
    ad_service.list_own_ads.side_effect = page

    with make_client(ad_service) as client:
        response = client.get(f"{path}?{query}")

    assert response.status_code == expected_status
    service_method = ad_service.list_own_ads if path == "/ads/mine" else ad_service.list_ads
    if expected_status == 200:
        values = {key: int(value) for key, value in [query.split("=")]}
        assert response.json()["limit"] == values.get("limit", 20)
        assert response.json()["offset"] == values.get("offset", 0)
        service_method.assert_awaited_once()
    else:
        service_method.assert_not_awaited()


def test_get_ad_returns_404_for_hidden_or_deleted_ad(ad_service: AsyncMock) -> None:
    ad_service.get_ad.return_value = None

    with make_client(ad_service) as client:
        response = client.get("/ads/17")

    assert response.status_code == 404


def test_create_ad_requires_and_passes_contacts(ad_service: AsyncMock) -> None:
    ad_service.create_ad.return_value = 17
    payload = {
        "title": "Puppy",
        "description": "Healthy puppy",
        "price_minor": 150_000,
        "category_id": 5,
    }

    with make_client(ad_service) as client:
        missing_contacts = client.post("/ads", json=payload)
        response = client.post("/ads", json={**payload, "contacts": "@owner"})

    assert missing_contacts.status_code == 400
    assert response.status_code == 201
    assert response.json() == {"status": "ok", "id": 17}
    assert ad_service.create_ad.await_args.args[0] == CreateAdCommand(
        title="Puppy",
        description="Healthy puppy",
        contacts="@owner",
        price_minor=150_000,
        category_id=5,
    )
    assert ad_service.create_ad.await_args.kwargs["actor"].user_id == 23


def test_patch_ad_updates_only_supplied_fields(ad_service: AsyncMock) -> None:
    ad_service.update_ad.return_value = make_view()

    with make_client(ad_service) as client:
        response = client.patch("/ads/17", json={"title": "New title"})

    assert response.status_code == 200
    changes = ad_service.update_ad.await_args.args[2]
    assert changes.title == "New title"
    assert changes.description is None
    assert changes.contacts is None


def test_patch_ad_treats_all_omitted_fields_as_unchanged(ad_service: AsyncMock) -> None:
    ad_service.update_ad.return_value = make_view()

    with make_client(ad_service) as client:
        response = client.patch("/ads/17", json={})

    assert response.status_code == 200
    assert ad_service.update_ad.await_args.args[2] == AdChanges()


@pytest.mark.parametrize(
    "field", ["title", "description", "contacts", "price_minor", "category_id"]
)
def test_patch_ad_rejects_explicit_null(ad_service: AsyncMock, field: str) -> None:
    with make_client(ad_service) as client:
        response = client.patch("/ads/17", json={field: None})

    assert response.status_code == 400
    ad_service.update_ad.assert_not_awaited()


def test_patch_ad_accepts_zero_price(ad_service: AsyncMock) -> None:
    ad_service.update_ad.return_value = make_view()

    with make_client(ad_service) as client:
        response = client.patch("/ads/17", json={"price_minor": 0})

    assert response.status_code == 200
    assert ad_service.update_ad.await_args.args[2] == AdChanges(price_minor=0)


def test_permission_error_is_http_403(ad_service: AsyncMock) -> None:
    ad_service.update_ad.side_effect = AdPermissionDeniedError

    with make_client(ad_service) as client:
        response = client.patch("/ads/17", json={"title": "Stolen"})

    assert response.status_code == 403


def test_delete_ad_returns_204(ad_service: AsyncMock) -> None:
    with make_client(ad_service) as client:
        response = client.delete("/ads/17")

    assert response.status_code == 204
    assert response.content == b""
    assert ad_service.delete_ad.await_args.args[0] == 17


def test_staff_hide_and_unhide_endpoints(ad_service: AsyncMock) -> None:
    ad_service.set_ad_hidden.return_value = make_view()
    staff = make_actor(id=99, role=UserRole.STAFF)

    with make_client(ad_service, staff) as client:
        hidden = client.post("/ads/17/hide")
        unhidden = client.post("/ads/17/unhide")

    assert hidden.status_code == 200
    assert unhidden.status_code == 200
    assert ad_service.set_ad_hidden.await_args_list[0].args[2] is True
    assert ad_service.set_ad_hidden.await_args_list[1].args[2] is False


def test_multipart_add_images_reads_bounded_uploads(ad_service: AsyncMock) -> None:
    ad_service.add_images.return_value = make_view(with_image=True)

    with make_client(ad_service) as client:
        response = client.post(
            "/ads/17/images",
            files=[("data", ("puppy.png", PNG_CONTENT, "image/png"))],
        )

    assert response.status_code == 200
    assert response.json()["images"][0]["position"] == 0
    uploads = ad_service.add_images.await_args.args[2]
    assert len(uploads) == 1
    assert uploads[0].filename == "puppy.png"
    assert uploads[0].content_type == "image/png"
    assert uploads[0].content == PNG_CONTENT


def test_multipart_replace_images(ad_service: AsyncMock) -> None:
    ad_service.replace_images.return_value = make_view(with_image=True)

    with make_client(ad_service) as client:
        response = client.put(
            "/ads/17/images",
            files=[("data", ("puppy.png", PNG_CONTENT, "image/png"))],
        )

    assert response.status_code == 200
    ad_service.replace_images.assert_awaited_once()


def test_invalid_image_is_http_400(ad_service: AsyncMock) -> None:
    ad_service.add_images.side_effect = InvalidAdImageError("image must be JPEG, PNG or WebP")

    with make_client(ad_service) as client:
        response = client.post(
            "/ads/17/images",
            files=[("data", ("puppy.txt", b"not an image", "text/plain"))],
        )

    assert response.status_code == 400


def test_reorder_and_delete_image_endpoints(ad_service: AsyncMock) -> None:
    ad_service.reorder_images.return_value = make_view(with_image=True)

    with make_client(ad_service) as client:
        reordered = client.put("/ads/17/images/order", json={"image_ids": [41]})
        deleted = client.delete("/ads/17/images/41")

    assert reordered.status_code == 200
    assert deleted.status_code == 204
    assert ad_service.reorder_images.await_args.args[2] == [41]
    assert ad_service.delete_image.await_args.args[:2] == (17, 41)


def test_image_content_endpoint_returns_bytes_and_media_type(ad_service: AsyncMock) -> None:
    ad_service.get_image_content.return_value = AdImageContent(
        content=PNG_CONTENT, content_type="image/png"
    )

    with make_client(ad_service) as client:
        response = client.get("/ads/17/images/41/content")

    assert response.status_code == 200
    assert response.content == PNG_CONTENT
    assert response.headers["content-type"] == "image/png"


def test_missing_image_content_is_404(ad_service: AsyncMock) -> None:
    ad_service.get_image_content.return_value = None

    with make_client(ad_service) as client:
        response = client.get("/ads/17/images/999/content")

    assert response.status_code == 404


@pytest.mark.parametrize(("method", "path"), [("POST", "/ads/17/images"), ("PUT", "/ads/17")])
def test_oversized_multipart_content_length_returns_413_before_upload_parsing(
    ad_service: AsyncMock,
    method: str,
    path: str,
) -> None:
    with make_client(ad_service) as client:
        response = client.request(
            method,
            path,
            content=b"not parsed",
            headers={
                "content-type": "multipart/form-data; boundary=unused",
                "content-length": str(MAX_AD_REQUEST_BODY_SIZE + 1),
            },
        )

    assert response.status_code == 413
    ad_service.add_images.assert_not_awaited()
    ad_service.edit_ad.assert_not_awaited()


@pytest.mark.parametrize(("method", "path"), [("POST", "/ads/17/images"), ("PUT", "/ads/17")])
def test_chunked_multipart_over_ceiling_returns_http_413(
    ad_service: AsyncMock,
    method: str,
    path: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.http.ad_upload_limit.MAX_AD_REQUEST_BODY_SIZE", 10)

    def body_chunks():
        yield b"123456"
        yield b"78901"
        yield b"unread"

    with make_client(ad_service) as client:
        response = client.request(
            method,
            path,
            content=body_chunks(),
            headers={"content-type": "multipart/form-data; boundary=unused"},
        )

    assert response.status_code == 413
    ad_service.add_images.assert_not_awaited()
    ad_service.edit_ad.assert_not_awaited()
