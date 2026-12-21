from abc import ABC, abstractmethod
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain import PasswordResetTokenHash
from app.domain.password_reset_token import PasswordResetToken


class PasswordResetTokenRepositoryContract(ABC):
    @abstractmethod
    async def create_token(
        self,
        *,
        user_id: int,
        token_hash: PasswordResetTokenHash,
        expires_at: datetime,
    ) -> PasswordResetToken: ...

    @abstractmethod
    async def get_user_id_by_token_hash(self, token_hash: PasswordResetTokenHash) -> int | None: ...

    @abstractmethod
    async def get_token_by_hash_for_update(
        self,
        token_hash: PasswordResetTokenHash,
    ) -> PasswordResetToken | None: ...

    @abstractmethod
    async def invalidate_active_tokens(self, user_id: int, used_at: datetime) -> None: ...


class PasswordResetTokenRepository(PasswordResetTokenRepositoryContract):
    def __init__(self, db_session: AsyncSession) -> None:
        self._db_session = db_session

    async def create_token(
        self,
        *,
        user_id: int,
        token_hash: PasswordResetTokenHash,
        expires_at: datetime,
    ) -> PasswordResetToken:
        token = PasswordResetToken(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self._db_session.add(token)
        await self._db_session.flush()
        return token

    async def get_user_id_by_token_hash(self, token_hash: PasswordResetTokenHash) -> int | None:
        return await self._db_session.scalar(
            select(PasswordResetToken.user_id).where(PasswordResetToken.token_hash == token_hash)
        )

    async def get_token_by_hash_for_update(
        self,
        token_hash: PasswordResetTokenHash,
    ) -> PasswordResetToken | None:
        stmt = (
            select(PasswordResetToken)
            .where(PasswordResetToken.token_hash == token_hash)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        result = await self._db_session.execute(stmt)
        return result.scalar_one_or_none()

    async def invalidate_active_tokens(self, user_id: int, used_at: datetime) -> None:
        stmt = (
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user_id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=used_at)
        )
        await self._db_session.execute(stmt)
