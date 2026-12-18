from abc import ABC, abstractmethod

from app.domain import User
from app.repositories.user_repository import DuplicateUserEmailError, UserRepositoryContract
from app.security.password_hasher import PasswordHasher
from app.services.exceptions import InvalidCredentialsError, UserAlreadyExistsError
from app.services.models import AuthResult
from app.services.session_service import SessionServiceContract

_DUMMY_PASSWORD_HASH = (
    "$argon2id$v=19$m=65536,t=3,p=4$O0zTa/IUgU6SMK65oBDmMQ$"
    "0dwBhnZAul34OJCYUzZaEqLm0N5KHFOroZtVAPkKAsw"
)


class AuthServiceContract(ABC):
    @abstractmethod
    async def register(
        self,
        *,
        email: str,
        display_name: str,
        password: str,
    ) -> AuthResult: ...

    @abstractmethod
    async def login(
        self,
        *,
        email: str,
        password: str,
    ) -> AuthResult: ...

    @abstractmethod
    async def logout(self, raw_session_token: str) -> None: ...

    @abstractmethod
    async def get_current_user(self, raw_session_token: str) -> User | None: ...


class AuthService(AuthServiceContract):
    def __init__(
        self,
        user_repo: UserRepositoryContract,
        session_service: SessionServiceContract,
        password_hasher: PasswordHasher,
    ) -> None:
        self._user_repo = user_repo
        self._session_service = session_service
        self._password_hasher = password_hasher

    async def register(
        self,
        *,
        email: str,
        display_name: str,
        password: str,
    ) -> AuthResult:
        try:
            user = await self._user_repo.create_user(
                email=email.strip().casefold(),
                display_name=display_name,
                password_hash=await self._password_hasher.hash(password),
            )
        except DuplicateUserEmailError as error:
            raise UserAlreadyExistsError() from error

        session_token = await self._session_service.create_for_user(user.id)
        return AuthResult(user=user, session_token=session_token)

    async def login(
        self,
        *,
        email: str,
        password: str,
    ) -> AuthResult:
        user = await self._user_repo.get_user_by_email(email.strip().casefold())

        if user is None:
            await self._password_hasher.verify(_DUMMY_PASSWORD_HASH, password)
            raise InvalidCredentialsError()

        if not await self._password_hasher.verify(user.password_hash, password):
            raise InvalidCredentialsError()

        user = await self._user_repo.get_user_by_id_for_update(user.id)

        if user is None or not user.is_active:
            raise InvalidCredentialsError()

        session_token = await self._session_service.create_for_user(user.id)
        return AuthResult(user=user, session_token=session_token)

    async def logout(self, raw_session_token: str) -> None:
        await self._session_service.revoke_by_token(raw_session_token)

    async def get_current_user(self, raw_session_token: str) -> User | None:
        user_id = await self._session_service.get_active_user_id(raw_session_token)

        if user_id is None:
            return None

        user = await self._user_repo.get_user_by_id(user_id)
        return user if user and user.is_active else None
