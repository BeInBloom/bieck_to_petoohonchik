"""Seed deterministic fixtures for the isolated browser-test database."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.engine import create_database_engine
from app.domain import Category, NewPassword, User, UserRole
from app.security.password_hasher import PasswordHasher

PARENT_CATEGORY_SLUG = "e2e-parent"
CHILD_CATEGORY_SLUG = "e2e-child"


async def seed_e2e_fixtures(database_url: str, *, staff_email: str, staff_password: str) -> None:
    engine = create_database_engine(database_url)
    try:
        async with AsyncSession(engine) as session, session.begin():
            await _seed_staff(session, staff_email, staff_password)
            parent = await _seed_category(
                session, name="E2E родительская категория", slug=PARENT_CATEGORY_SLUG
            )
            await session.flush()
            await _seed_category(
                session,
                name="E2E дочерняя категория",
                slug=CHILD_CATEGORY_SLUG,
                parent_id=parent.id,
            )
    finally:
        await engine.dispose()


async def _seed_staff(session: AsyncSession, email: str, password: str) -> None:
    result = await session.execute(select(User).where(User.email == email))
    staff = result.scalar_one_or_none()
    password_hash = await PasswordHasher().hash(NewPassword(password))
    if staff is None:
        session.add(
            User(
                email=email,
                display_name="E2E Staff",
                password_hash=password_hash,
                role=UserRole.STAFF,
                is_active=True,
            )
        )
        return

    staff.display_name = "E2E Staff"
    staff.password_hash = password_hash
    staff.role = UserRole.STAFF
    staff.is_active = True


async def _seed_category(
    session: AsyncSession, *, name: str, slug: str, parent_id: int | None = None
) -> Category:
    result = await session.execute(select(Category).where(Category.slug == slug))
    category = result.scalar_one_or_none()
    if category is None:
        category = Category(name=name, slug=slug, parent_id=parent_id)
        session.add(category)
    else:
        category.name = name
        category.parent_id = parent_id
    return category
