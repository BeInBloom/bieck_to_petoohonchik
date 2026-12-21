from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

from sqlalchemy.ext.asyncio import AsyncSession

from app.domain import NewPassword, RawPasswordResetToken, normalize_email
from app.repositories.password_reset_token_repository import (
    PasswordResetTokenRepositoryContract,
)
from app.repositories.user_repository import UserRepositoryContract
from app.security.password_hasher import PasswordHasher
from app.security.password_reset_token_hasher import PasswordResetTokenHasher
from app.services.exceptions import ServiceError
from app.services.session_service import SessionServiceContract


class InvalidPasswordResetTokenError(ServiceError):
    pass


@dataclass(frozen=True, slots=True)
class PasswordResetEmail:
    email: str
    raw_token: RawPasswordResetToken = field(repr=False)


class PasswordResetServiceContract(ABC):
    @abstractmethod
    async def request_reset(self, *, email: str) -> PasswordResetEmail | None: ...

    @abstractmethod
    async def reset_password(
        self, *, raw_token: RawPasswordResetToken, new_password: NewPassword
    ) -> None: ...


class PasswordResetService(PasswordResetServiceContract):
    def __init__(
        self,
        user_repo: UserRepositoryContract,
        token_repo: PasswordResetTokenRepositoryContract,
        session_service: SessionServiceContract,
        password_hasher: PasswordHasher,
        db_session: AsyncSession,
        token_hasher: PasswordResetTokenHasher | None = None,
        *,
        token_ttl: timedelta = timedelta(hours=1),
    ) -> None:
        self._user_repo = user_repo
        self._token_repo = token_repo
        self._session_service = session_service
        self._password_hasher = password_hasher
        self._db_session = db_session
        self._token_hasher = token_hasher or PasswordResetTokenHasher()
        self._token_ttl = token_ttl

    async def request_reset(self, *, email: str) -> PasswordResetEmail | None:
        user = await self._user_repo.get_user_by_email(normalize_email(email), for_update=True)
        if user is None or not user.is_active:
            return None

        now = self._now()
        raw_token = RawPasswordResetToken(token_urlsafe(32))
        await self._token_repo.invalidate_active_tokens(user.id, now)
        await self._token_repo.create_token(
            user_id=user.id,
            token_hash=self._token_hasher.hash(raw_token),
            expires_at=now + self._token_ttl,
        )
        await self._db_session.commit()
        return PasswordResetEmail(email=user.email, raw_token=raw_token)

    async def reset_password(
        self, *, raw_token: RawPasswordResetToken, new_password: NewPassword
    ) -> None:
        token_hash = self._token_hasher.hash(raw_token)
        user_id = await self._token_repo.get_user_id_by_token_hash(token_hash)
        if user_id is None:
            raise InvalidPasswordResetTokenError()

        # All password operations lock the user before touching tokens.
        user = await self._user_repo.get_user_by_id_for_update(user_id)
        if user is None or not user.is_active:
            raise InvalidPasswordResetTokenError()

        token = await self._token_repo.get_token_by_hash_for_update(token_hash)
        now = self._now()
        if (
            token is None
            or token.user_id != user.id
            or token.used_at is not None
            or token.expires_at <= now
        ):
            raise InvalidPasswordResetTokenError()

        password_hash = await self._password_hasher.hash(new_password)
        await self._user_repo.update_password(user, password_hash)
        await self._token_repo.invalidate_active_tokens(user.id, now)
        await self._session_service.revoke_all_for_user(user.id)
        await self._db_session.commit()

    def _now(self) -> datetime:
        return datetime.now(timezone.utc)
