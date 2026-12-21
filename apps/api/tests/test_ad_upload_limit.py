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
@pytest.mark.parametrize(
    "content_length",
    [upload_limit.MAX_AD_REQUEST_BODY_SIZE, upload_limit.MAX_AD_REQUEST_BODY_SIZE + 1],
)
async def test_content_length_limit_accepts_exact_limit_and_rejects_max_plus_one(
    content_length: int,
) -> None:
    app = AsyncMock()
    receive = AsyncMock()
    middleware = AdImageRequestBodyLimitMiddleware(app)

    await middleware(
        make_scope(content_length=content_length),
        receive,
        AsyncMock(),
    )

    if content_length == upload_limit.MAX_AD_REQUEST_BODY_SIZE:
        app.assert_awaited_once()
    else:
        app.assert_not_awaited()
        receive.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("body", [b"1234567890", b"12345678901"])
async def test_streamed_body_accepts_exact_limit_and_rejects_max_plus_one(
    monkeypatch: pytest.MonkeyPatch,
    body: bytes,
) -> None:
    monkeypatch.setattr(upload_limit, "MAX_AD_REQUEST_BODY_SIZE", 10)
    messages = iter([{"type": "http.request", "body": body, "more_body": False}])

    async def receive() -> ReceiveMessage:
        return cast(ReceiveMessage, next(messages))

    received = []

    async def app(scope: Scope, receive, send) -> None:
        received.append(await receive())

    middleware = AdImageRequestBodyLimitMiddleware(app)

    if len(body) == 10:
        await middleware(make_scope(), receive, AsyncMock())
        assert received[0]["body"] == body
    else:
        with pytest.raises(ClientException) as error:
            await middleware(make_scope(), receive, AsyncMock())
        assert error.value.status_code == 413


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
