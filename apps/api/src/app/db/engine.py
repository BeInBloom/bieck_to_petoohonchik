from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine


def create_database_engine(database_url: str) -> AsyncEngine:
    return create_async_engine(database_url, hide_parameters=True)


class RequestSession(AsyncSession):
    async def commit(self) -> None:
        # A failed before-send commit aborts the response before normal session cleanup.
        try:
            await super().commit()
        except Exception:
            await self.rollback()
            raise
