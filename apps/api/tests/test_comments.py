from datetime import datetime, timezone
from unittest.mock import AsyncMock

import pytest
from litestar import Litestar
from litestar.di import Provide
from litestar.exceptions import NotAuthorizedException
from litestar.testing import TestClient

from app.domain import User, UserRole
from app.domain.comment import Comment
from app.http.controllers.comments import CommentsController, StaffCommentsController
from app.services.comment_service import CommentAdNotFoundError, CommentServiceContract


def _user(role: UserRole = UserRole.USER) -> User:
    return User(
        id=23,
        email="user@example.com",
        display_name="Comment author",
        password_hash="hash",
        role=role,
    )


def _comment(*, hidden_at: datetime | None = None) -> Comment:
    return Comment(
        id=11,
        ad_id=7,
        author_id=23,
        content="Is it available?",
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        hidden_at=hidden_at,
        author=_user(),
    )


def _build_client(
    comment_service: AsyncMock,
    current_user: User | None,
) -> TestClient:
    def provide_comment_service() -> CommentServiceContract:
        return comment_service

    def provide_required_current_user() -> User:
        if current_user is None:
            raise NotAuthorizedException("not authenticated")
        return current_user

    app = Litestar(
        route_handlers=[CommentsController, StaffCommentsController],
        dependencies={
            "current_user": Provide(lambda: current_user, sync_to_thread=False),
            "comment_service": Provide(provide_comment_service, sync_to_thread=False),
            "required_current_user": Provide(
                provide_required_current_user,
                sync_to_thread=False,
            ),
        },
    )
    return TestClient(app)


def test_public_list_returns_visible_comments() -> None:
    service = AsyncMock(spec=CommentServiceContract)
    service.list_visible_comments.return_value = [_comment()]

    with _build_client(service, None) as client:
        response = client.get("/ads/7/comments")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": 11,
            "ad_id": 7,
            "content": "Is it available?",
            "created_at": "2026-01-01T00:00:00Z",
            "author": {"id": 23, "display_name": "Comment author"},
        }
    ]
    service.list_visible_comments.assert_awaited_once_with(7, None)


def test_create_uses_current_user_and_accepts_only_content() -> None:
    service = AsyncMock(spec=CommentServiceContract)
    service.create_comment.return_value = 11

    with _build_client(service, _user()) as client:
        response = client.post("/ads/7/comments", json={"content": "  Is it available?  "})

    assert response.status_code == 201
    assert response.json() == {"status": "ok", "id": 11}
    service.create_comment.assert_awaited_once_with(
        ad_id=7,
        author_id=23,
        content="Is it available?",
    )


def test_create_rejects_author_spoofing_fields() -> None:
    service = AsyncMock(spec=CommentServiceContract)

    with _build_client(service, _user()) as client:
        response = client.post(
            "/ads/7/comments",
            json={"content": "Hello", "author_id": 999},
        )

    assert response.status_code == 400
    service.create_comment.assert_not_awaited()


def test_guest_cannot_create_comment() -> None:
    service = AsyncMock(spec=CommentServiceContract)

    with _build_client(service, None) as client:
        response = client.post("/ads/7/comments", json={"content": "Hello"})

    assert response.status_code == 401
    service.create_comment.assert_not_awaited()


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_unavailable_ad_returns_404(method: str) -> None:
    service = AsyncMock(spec=CommentServiceContract)
    service.list_visible_comments.side_effect = CommentAdNotFoundError
    service.create_comment.side_effect = CommentAdNotFoundError

    with _build_client(service, _user()) as client:
        response = client.request(
            method,
            "/ads/999/comments",
            json={"content": "Hello"} if method == "POST" else None,
        )

    assert response.status_code == 404


def test_staff_list_includes_hidden_comments() -> None:
    hidden_at = datetime(2026, 1, 2, tzinfo=timezone.utc)
    service = AsyncMock(spec=CommentServiceContract)
    service.list_all_comments.return_value = [_comment(hidden_at=hidden_at)]

    with _build_client(service, _user(UserRole.STAFF)) as client:
        response = client.get("/staff/comments")

    assert response.status_code == 200
    assert response.json()[0]["hidden_at"] == "2026-01-02T00:00:00Z"
    service.list_all_comments.assert_awaited_once_with()


@pytest.mark.parametrize(
    ("role", "expected_status"),
    [(None, 401), (UserRole.USER, 403)],
)
def test_staff_list_rejects_guests_and_regular_users(
    role: UserRole | None,
    expected_status: int,
) -> None:
    service = AsyncMock(spec=CommentServiceContract)
    user = None if role is None else _user(role)

    with _build_client(service, user) as client:
        response = client.get("/staff/comments")

    assert response.status_code == expected_status
    service.list_all_comments.assert_not_awaited()


@pytest.mark.parametrize("hidden", [True, False])
def test_staff_can_hide_and_unhide_comment(hidden: bool) -> None:
    hidden_at = datetime(2026, 1, 2, tzinfo=timezone.utc) if hidden else None
    service = AsyncMock(spec=CommentServiceContract)
    service.set_comment_hidden.return_value = _comment(hidden_at=hidden_at)

    with _build_client(service, _user(UserRole.STAFF)) as client:
        response = client.patch("/staff/comments/11", json={"hidden": hidden})

    assert response.status_code == 200
    assert (response.json()["hidden_at"] is not None) is hidden
    service.set_comment_hidden.assert_awaited_once_with(11, hidden)


@pytest.mark.parametrize(
    ("role", "expected_status"),
    [(None, 401), (UserRole.USER, 403)],
)
def test_staff_moderation_rejects_guests_and_regular_users(
    role: UserRole | None,
    expected_status: int,
) -> None:
    service = AsyncMock(spec=CommentServiceContract)
    user = None if role is None else _user(role)

    with _build_client(service, user) as client:
        response = client.patch("/staff/comments/11", json={"hidden": True})

    assert response.status_code == expected_status
    service.set_comment_hidden.assert_not_awaited()


def test_staff_moderation_returns_404_for_missing_comment() -> None:
    service = AsyncMock(spec=CommentServiceContract)
    service.set_comment_hidden.return_value = None

    with _build_client(service, _user(UserRole.STAFF)) as client:
        response = client.patch("/staff/comments/999", json={"hidden": True})

    assert response.status_code == 404
