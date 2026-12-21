from app.domain import Actor, User, UserRole


def test_actor_from_active_user_contains_only_identity_and_role() -> None:
    user = User(
        id=7,
        email="user@example.com",
        display_name="User",
        password_hash="secret-hash",
        role=UserRole.STAFF,
        is_active=True,
    )

    actor = Actor.from_user(user)

    assert actor == Actor(user_id=7, role=UserRole.STAFF)


def test_actor_is_not_created_from_disabled_user() -> None:
    user = User(
        id=7,
        email="user@example.com",
        display_name="User",
        password_hash="secret-hash",
        is_active=False,
    )

    assert Actor.from_user(user) is None
