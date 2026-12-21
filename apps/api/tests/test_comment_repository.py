import asyncio
from datetime import datetime, timezone

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.domain.comment import Comment
from app.repositories.comment_repository import CommentRepository


def _seed_comments(db_session_factory: async_sessionmaker[AsyncSession]) -> None:
    async def run_test() -> None:
        async with db_session_factory() as session:
            first_author_id = await session.scalar(
                text(
                    'INSERT INTO "user" (email, display_name, password_hash) '
                    "VALUES ('first@example.com', 'First author', 'hash') RETURNING id"
                )
            )
            second_author_id = await session.scalar(
                text(
                    'INSERT INTO "user" (email, display_name, password_hash) '
                    "VALUES ('second@example.com', 'Second author', 'hash') RETURNING id"
                )
            )
            category_id = await session.scalar(
                text("INSERT INTO category (name, slug) VALUES ('Dogs', 'dogs') RETURNING id")
            )
            first_ad_id = await session.scalar(
                text(
                    "INSERT INTO ad "
                    "(title, description, contacts, price_minor, category_id, owner_id) "
                    "VALUES ('First ad', 'Description', '@owner', 100, "
                    ":category_id, :owner_id) RETURNING id"
                ),
                {"category_id": category_id, "owner_id": first_author_id},
            )
            second_ad_id = await session.scalar(
                text(
                    "INSERT INTO ad "
                    "(title, description, contacts, price_minor, category_id, owner_id) "
                    "VALUES ('Second ad', 'Description', '@owner', 200, "
                    ":category_id, :owner_id) RETURNING id"
                ),
                {"category_id": category_id, "owner_id": first_author_id},
            )

            session.add_all(
                [
                    Comment(
                        ad_id=first_ad_id,
                        author_id=first_author_id,
                        content="First visible",
                        created_at=datetime(2026, 1, 1, 10, tzinfo=timezone.utc),
                    ),
                    Comment(
                        ad_id=first_ad_id,
                        author_id=second_author_id,
                        content="Hidden",
                        created_at=datetime(2026, 1, 1, 9, tzinfo=timezone.utc),
                        hidden_at=datetime(2026, 1, 2, tzinfo=timezone.utc),
                    ),
                    Comment(
                        ad_id=first_ad_id,
                        author_id=second_author_id,
                        content="Second visible",
                        created_at=datetime(2026, 1, 1, 10, tzinfo=timezone.utc),
                    ),
                    Comment(
                        ad_id=second_ad_id,
                        author_id=first_author_id,
                        content="Other ad",
                        created_at=datetime(2026, 1, 1, 8, tzinfo=timezone.utc),
                    ),
                ]
            )
            await session.commit()

    asyncio.run(run_test())


def test_public_repository_lists_only_visible_comments_in_stable_order(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _seed_comments(db_session_factory)

    async def run_test() -> None:
        async with db_session_factory() as session:
            comments = await CommentRepository(session).list_visible_comments(1)

            assert [comment.id for comment in comments] == [1, 3]
            assert [comment.content for comment in comments] == ["First visible", "Second visible"]
            assert [comment.author.display_name for comment in comments] == [
                "First author",
                "Second author",
            ]

    asyncio.run(run_test())


def test_staff_repository_lists_visible_and_hidden_comments_in_stable_order(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _seed_comments(db_session_factory)

    async def run_test() -> None:
        async with db_session_factory() as session:
            comments = await CommentRepository(session).list_all_comments()

            assert [comment.id for comment in comments] == [4, 2, 1, 3]
            assert comments[1].hidden_at is not None
            assert comments[1].author.display_name == "Second author"

    asyncio.run(run_test())


def test_created_comment_is_immediately_visible(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _seed_comments(db_session_factory)

    async def run_test() -> None:
        async with db_session_factory() as session:
            created_id = await CommentRepository(session).create_comment(
                ad_id=1,
                author_id=2,
                content="New comment",
            )
            await session.commit()

        async with db_session_factory() as session:
            repository = CommentRepository(session)
            created = await session.get(Comment, created_id)
            visible = await repository.list_visible_comments(1)

            assert created is not None
            assert created.author_id == 2
            assert created.content == "New comment"
            assert created.hidden_at is None
            assert created.created_at is not None
            assert created_id in [comment.id for comment in visible]

    asyncio.run(run_test())


def test_repository_hides_and_restores_comment(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    _seed_comments(db_session_factory)

    async def run_test() -> None:
        async with db_session_factory() as session:
            repository = CommentRepository(session)

            hidden = await repository.set_comment_hidden(1, True)
            assert hidden is not None
            assert hidden.hidden_at is not None
            assert [comment.id for comment in await repository.list_visible_comments(1)] == [3]

            restored = await repository.set_comment_hidden(1, False)
            assert restored is not None
            assert restored.hidden_at is None
            assert [comment.id for comment in await repository.list_visible_comments(1)] == [1, 3]

            assert await repository.set_comment_hidden(999, True) is None

    asyncio.run(run_test())
