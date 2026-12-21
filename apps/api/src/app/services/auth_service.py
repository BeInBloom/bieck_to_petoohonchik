from abc import ABC, abstractmethod
from datetime import datetime, timezone

from email_validator import EmailNotValidError, validate_email
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain import (
    NewPassword,
    RawSessionToken,
    User,
    normalize_email,
)
from app.repositories.password_reset_token_repository import (
    PasswordResetTokenRepositoryContract,
)
from app.repositories.user_repository import DuplicateUserEmailError, UserRepositoryContract
from app.security.password_hasher import PasswordHasher
from app.services.exceptions import InvalidCredentialsError, ServiceError, UserAlreadyExistsError
from app.services.models import AuthResult
from app.services.session_service import SessionServiceContract

_DUMMY_PASSWORD_HASH = (
    "$argon2id$v=19$m=65536,t=3,p=4$O0zTa/IUgU6SMK65oBDmMQ$"
    "0dwBhnZAul34OJCYUzZaEqLm0N5KHFOroZtVAPkKAsw"
)


class InvalidEmailError(ServiceError):
    pass


class InvalidDisplayNameError(ServiceError):
    pass


def _normalize_display_name(raw: str) -> str:
    display_name = raw.strip()
    if not display_name or len(display_name) > 128:
        raise InvalidDisplayNameError()
    return display_name


class AuthServiceContract(ABC):
    @abstractmethod
    async def register(
        self,
        *,
        email: str,
        display_name: str,
        password: NewPassword,
    ) -> AuthResult: ...

    @abstractmethod
    async def login(
        self,
        *,
        email: str,
        password: str,
    ) -> AuthResult: ...

    @abstractmethod
    async def logout(self, raw_session_token: RawSessionToken) -> None: ...

    @abstractmethod
    async def get_current_user(self, raw_session_token: RawSessionToken) -> User | None: ...

    @abstractmethod
    async def change_password(
        self,
        *,
        current_session_token: RawSessionToken,
        current_password: str,
        new_password: NewPassword,
    ) -> None: ...


class AuthService(AuthServiceContract):
    def __init__(
        self,
        user_repo: UserRepositoryContract,
        session_service: SessionServiceContract,
        password_hasher: PasswordHasher,
        password_reset_token_repo: PasswordResetTokenRepositoryContract,
        db_session: AsyncSession,
    ) -> None:
        self._user_repo = user_repo
        self._session_service = session_service
        self._password_hasher = password_hasher
        self._password_reset_token_repo = password_reset_token_repo
        self._db_session = db_session

    async def register(
        self,
        *,
        email: str,
        display_name: str,
        password: NewPassword,
    ) -> AuthResult:
        normalized_email = normalize_email(email)
        try:
            validate_email(normalized_email, check_deliverability=False)
        except EmailNotValidError as error:
            raise InvalidEmailError from error

        normalized_display_name = _normalize_display_name(display_name)
        try:
            user = await self._user_repo.create_user(
                email=normalized_email,
                display_name=normalized_display_name,
                password_hash=await self._password_hasher.hash(password),
            )
        except DuplicateUserEmailError as error:
            raise UserAlreadyExistsError() from error

        session_token = await self._session_service.create_for_user(user.id)
        await self._db_session.commit()
        return AuthResult(user=user, session_token=session_token)

    async def login(
        self,
        *,
        email: str,
        password: str,
    ) -> AuthResult:
        user = await self._user_repo.get_user_by_email(normalize_email(email))

        if user is None:
            await self._password_hasher.verify(_DUMMY_PASSWORD_HASH, password)
            raise InvalidCredentialsError()

        if not await self._password_hasher.verify(user.password_hash, password):
            raise InvalidCredentialsError()

        user = await self._user_repo.get_user_by_id_for_update(user.id)

        if user is None or not user.is_active:
            raise InvalidCredentialsError()

        if not await self._password_hasher.verify(user.password_hash, password):
            raise InvalidCredentialsError()

        session_token = await self._session_service.create_for_user(user.id)
        await self._db_session.commit()
        return AuthResult(user=user, session_token=session_token)

    async def logout(self, raw_session_token: RawSessionToken) -> None:
        await self._session_service.revoke_by_token(raw_session_token)
        await self._db_session.commit()

    async def get_current_user(self, raw_session_token: RawSessionToken) -> User | None:
        user_id = await self._session_service.get_active_user_id(raw_session_token)

        if user_id is None:
            return None

        user = await self._user_repo.get_user_by_id(user_id)
        return user if user and user.is_active else None

    async def change_password(
        self,
        *,
        current_session_token: RawSessionToken,
        current_password: str,
        new_password: NewPassword,
    ) -> None:
        user_id = await self._session_service.get_active_user_id(current_session_token)
        if user_id is None:
            raise InvalidCredentialsError()

        user = await self._user_repo.get_user_by_id_for_update(user_id)
        if user is None or not user.is_active:
            raise InvalidCredentialsError()

        if not await self._password_hasher.verify(user.password_hash, current_password):
            raise InvalidCredentialsError()

        password_hash = await self._password_hasher.hash(new_password)
        await self._user_repo.update_password(user, password_hash)
        await self._password_reset_token_repo.invalidate_active_tokens(
            user.id,
            datetime.now(timezone.utc),
        )
        await self._session_service.revoke_other_sessions(user.id, current_session_token)
        await self._db_session.commit()
