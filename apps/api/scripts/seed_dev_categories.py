"""Provide categories for the first local ad without changing an existing catalog."""

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.engine import create_database_engine
from app.domain import Category

DEV_CATEGORIES = {
    "dogs": "Собаки",
    "cats": "Кошки",
    "birds": "Птицы",
    "rodents": "Грызуны",
    "fish": "Рыбки",
    "other-pets": "Другие питомцы",
    "supplies": "Зоотовары",
}


async def seed_dev_categories(settings: Settings) -> None:
    if settings.app_env != "dev":
        return

    engine = create_database_engine(settings.database_url)
    try:
        async with AsyncSession(engine) as session, session.begin():
            if await session.scalar(select(Category.id).limit(1)) is not None:
                return

            session.add_all(Category(slug=slug, name=name) for slug, name in DEV_CATEGORIES.items())
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed_dev_categories(Settings()))
