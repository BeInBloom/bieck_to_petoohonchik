import pytest
from scripts.seed_dev_categories import seed_dev_categories
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings
from app.domain import Category


@pytest.mark.asyncio
async def test_dev_setup_only_populates_an_empty_dev_catalog(
    test_settings: Settings,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> None:
    for env in ("test", "prod"):
        await seed_dev_categories(test_settings.model_copy(update={"app_env": env}))
    async with db_session_factory() as session:
        assert await session.scalar(select(Category.id)) is None

    dev = test_settings.model_copy(update={"app_env": "dev"})
    await seed_dev_categories(dev)
    async with db_session_factory.begin() as session:
        categories = (await session.scalars(select(Category))).all()
        assert {"dogs", "cats", "supplies"} <= {category.slug for category in categories}
        keep = categories[0]
        keep.name = "Моя категория"
        for category in categories[1:]:
            await session.delete(category)

    await seed_dev_categories(dev)
    async with db_session_factory() as session:
        assert (await session.scalars(select(Category.name))).all() == ["Моя категория"]
