from litestar.exceptions import ClientException
from litestar.status_codes import HTTP_413_REQUEST_ENTITY_TOO_LARGE
from litestar.types import (
    ASGIApp,
    HTTPResponseBodyEvent,
    HTTPResponseStartEvent,
    Receive,
    ReceiveMessage,
    Scope,
    Send,
)

from app.services.ad_image_validation import MAX_AD_IMAGE_SIZE_BYTES, MAX_AD_IMAGES

MAX_AD_REQUEST_BODY_SIZE = MAX_AD_IMAGES * MAX_AD_IMAGE_SIZE_BYTES + 1024 * 1024


class AdImageRequestBodyLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if not self._is_image_upload(scope):
            await self._app(scope, receive, send)
            return

        content_length = self._content_length(scope)
        if content_length is not None and content_length > MAX_AD_REQUEST_BODY_SIZE:
            await self._reject_content_length(send)
            return

        received_bytes = 0

        async def limited_receive() -> ReceiveMessage:
            nonlocal received_bytes
            message = await receive()
            if message["type"] == "http.request":
                received_bytes += len(message.get("body", b""))
                if received_bytes > MAX_AD_REQUEST_BODY_SIZE:
                    raise ClientException(
                        "Request Entity Too Large",
                        status_code=HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    )
            return message

        await self._app(scope, limited_receive, send)

    @staticmethod
    def _is_image_upload(scope: Scope) -> bool:
        if scope["type"] != "http" or scope["method"] not in {"POST", "PUT"}:
            return False
        path_parts = scope["path"].rstrip("/").split("/")
        return (
            len(path_parts) in (3, 4)
            and path_parts[1] == "ads"
            and path_parts[2].isdigit()
            and (
                path_parts[3:] == ["images"] or (len(path_parts) == 3 and scope["method"] == "PUT")
            )
        )

    @staticmethod
    def _content_length(scope: Scope) -> int | None:
        for name, value in scope["headers"]:
            if name.lower() == b"content-length":
                try:
                    return int(value)
                except ValueError:
                    return None
        return None

    @staticmethod
    async def _reject_content_length(send: Send) -> None:
        content = b'{"detail":"Request Entity Too Large","status_code":413}'
        start_message: HTTPResponseStartEvent = {
            "type": "http.response.start",
            "status": HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(content)).encode()),
            ],
        }
        body_message: HTTPResponseBodyEvent = {
            "type": "http.response.body",
            "body": content,
            "more_body": False,
        }
        await send(start_message)
        await send(body_message)
