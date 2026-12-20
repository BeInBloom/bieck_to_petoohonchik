from typing import cast
from unittest.mock import AsyncMock

import pytest
from litestar.exceptions import ClientException
from litestar.types import ReceiveMessage, Scope

import app.http.ad_upload_limit as upload_limit
from app.http.ad_upload_limit import AdImageRequestBodyLimitMiddleware


def make_scope(*, path: str = "/ads/17/images", content_length: int | None = None) -> Scope:
    headers = [] if content_length is None else [(b"content-length", str(content_length).encode())]
    return cast(
        Scope,
        {
            "type": "http",
            "method": "POST",
            "path": path,
            "headers": headers,
        },
    )


@pytest.mark.asyncio
async def test_content_length_limit_rejects_before_calling_multipart_app() -> None:
    app = AsyncMock()
    receive = AsyncMock()
    middleware = AdImageRequestBodyLimitMiddleware(app)

    await middleware(
        make_scope(content_length=upload_limit.MAX_AD_REQUEST_BODY_SIZE + 1),
        receive,
        AsyncMock(),
    )

    app.assert_not_awaited()
    receive.assert_not_awaited()


@pytest.mark.asyncio
async def test_streamed_body_limit_rejects_without_reading_remaining_body(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(upload_limit, "MAX_AD_REQUEST_BODY_SIZE", 10)
    messages = iter(
        [
            {"type": "http.request", "body": b"123456", "more_body": True},
            {"type": "http.request", "body": b"78901", "more_body": True},
            {"type": "http.request", "body": b"unread", "more_body": False},
        ]
    )

    async def receive() -> ReceiveMessage:
        return cast(ReceiveMessage, next(messages))

    async def app(scope: Scope, receive, send) -> None:
        await receive()
        await receive()
        await receive()

    middleware = AdImageRequestBodyLimitMiddleware(app)

    with pytest.raises(ClientException) as error:
        await middleware(make_scope(), receive, AsyncMock())

    assert error.value.status_code == 413
    assert next(messages)["body"] == b"unread"


@pytest.mark.asyncio
async def test_body_limit_does_not_change_non_image_routes() -> None:
    app = AsyncMock()
    middleware = AdImageRequestBodyLimitMiddleware(app)

    await middleware(
        make_scope(path="/auth/register", content_length=upload_limit.MAX_AD_REQUEST_BODY_SIZE + 1),
        AsyncMock(),
        AsyncMock(),
    )

    app.assert_awaited_once()
