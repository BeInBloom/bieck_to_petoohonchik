from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

from app.domain import RawSessionToken, Session
from app.repositories.session_repository import SessionRepositoryContract
from app.security.session_token_hasher import SessionTokenHasher


class SessionServiceContract(ABC):
    @abstractmethod
    async def create_for_user(self, user_id: int) -> RawSessionToken: ...

    @abstractmethod
    async def get_active_session(self, raw_token: RawSessionToken) -> Session | None: ...

    @abstractmethod
    async def get_active_user_id(self, raw_token: RawSessionToken) -> int | None: ...

    @abstractmethod
    async def revoke_by_token(self, raw_token: RawSessionToken) -> None: ...

    @abstractmethod
    async def revoke_all_for_user(self, user_id: int) -> None: ...

    @abstractmethod
    async def revoke_other_sessions(
        self, user_id: int, current_raw_token: RawSessionToken
    ) -> None: ...


class SessionService(SessionServiceContract):
    def __init__(
        self,
        session_repo: SessionRepositoryContract,
        token_hasher: SessionTokenHasher | None = None,
        *,
        session_ttl: timedelta = timedelta(days=30),
    ) -> None:
        self._session_repo = session_repo
        self._token_hasher = token_hasher or SessionTokenHasher()
        self._session_ttl = session_ttl

    async def create_for_user(self, user_id: int) -> RawSessionToken:
        raw_token = RawSessionToken(token_urlsafe(32))
        expires_at = self._now() + self._session_ttl

        await self._session_repo.create_session(
            user_id=user_id,
            token_hash=self._token_hasher.hash(raw_token),
            expires_at=expires_at,
        )

        return raw_token

    async def get_active_session(self, raw_token: RawSessionToken) -> Session | None:
        return await self._session_repo.get_active_session_by_token_hash(
            self._token_hasher.hash(raw_token)
        )

    async def get_active_user_id(self, raw_token: RawSessionToken) -> int | None:
        session = await self.get_active_session(raw_token)

        if session is None:
            return None

        return session.user_id

    async def revoke_by_token(self, raw_token: RawSessionToken) -> None:
        await self._session_repo.revoke_session_by_token_hash(
            self._token_hasher.hash(raw_token),
            self._now(),
        )

    async def revoke_all_for_user(self, user_id: int) -> None:
        await self._session_repo.revoke_user_sessions(user_id, self._now())

    async def revoke_other_sessions(self, user_id: int, current_raw_token: RawSessionToken) -> None:
        await self._session_repo.revoke_user_sessions_except_token_hash(
            user_id,
            self._token_hasher.hash(current_raw_token),
            self._now(),
        )

    def _now(self) -> datetime:
        return datetime.now(timezone.utc)
