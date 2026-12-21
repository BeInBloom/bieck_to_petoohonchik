from litestar import Request
from litestar.di import Provide
from litestar.exceptions import NotAuthorizedException
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.domain import Actor, RawSessionToken, User
from app.repositories.ad_repository import AdRepository, AdRepositoryContract
from app.repositories.category_repository import CategoryRepository, CategoryRepositoryContract
from app.repositories.comment_repository import CommentRepository, CommentRepositoryContract
from app.repositories.password_reset_token_repository import (
    PasswordResetTokenRepository,
    PasswordResetTokenRepositoryContract,
)
from app.repositories.session_repository import SessionRepository, SessionRepositoryContract
from app.repositories.user_repository import UserRepository, UserRepositoryContract
from app.security.password_hasher import PasswordHasher
from app.security.password_reset_token_hasher import PasswordResetTokenHasher
from app.services.ad_image_storage import AdImageStorage, LocalAdImageStorage
from app.services.ad_service import AdService, AdServiceContract
from app.services.auth_service import AuthService, AuthServiceContract
from app.services.category_service import CategoryService, CategoryServiceContract
from app.services.comment_service import CommentService, CommentServiceContract
from app.services.password_reset_mailer import (
    PasswordResetMailerContract,
    SMTPConfig,
    SMTPPasswordResetMailer,
)
from app.services.password_reset_service import PasswordResetService, PasswordResetServiceContract
from app.services.session_service import SessionService, SessionServiceContract

SESSION_COOKIE_NAME = "session"


async def provide_category_repository(
    db_session: AsyncSession,
) -> CategoryRepositoryContract:
    return CategoryRepository(db_session)


async def provide_category_service(
    category_repository: CategoryRepositoryContract,
    db_session: AsyncSession,
) -> CategoryServiceContract:
    return CategoryService(category_repository, db_session)


def get_category_dependencies() -> dict[str, Provide]:
    return {
        "category_repository": Provide(provide_category_repository),
        "category_service": Provide(provide_category_service),
    }


async def provide_ad_repository(db_session: AsyncSession) -> AdRepositoryContract:
    return AdRepository(db_session)


def provide_ad_image_storage(settings: Settings) -> AdImageStorage:
    return LocalAdImageStorage(settings.media_root)


async def provide_ad_service(
    ad_repository: AdRepositoryContract,
    category_repository: CategoryRepositoryContract,
    ad_image_storage: AdImageStorage,
    db_session: AsyncSession,
) -> AdServiceContract:
    return AdService(ad_repository, category_repository, ad_image_storage, db_session)


def get_ad_dependencies() -> dict[str, Provide]:
    return {
        "ad_repository": Provide(provide_ad_repository),
        "ad_image_storage": Provide(provide_ad_image_storage, sync_to_thread=True),
        "ad_service": Provide(provide_ad_service),
    }


async def provide_comment_repository(db_session: AsyncSession) -> CommentRepositoryContract:
    return CommentRepository(db_session)


async def provide_comment_service(
    comment_repository: CommentRepositoryContract,
    ad_repository: AdRepositoryContract,
    db_session: AsyncSession,
) -> CommentServiceContract:
    return CommentService(comment_repository, ad_repository, db_session)


def get_comment_dependencies() -> dict[str, Provide]:
    return {
        "comment_repository": Provide(provide_comment_repository),
        "comment_service": Provide(provide_comment_service),
    }


async def provide_user_repository(db_session: AsyncSession) -> UserRepositoryContract:
    return UserRepository(db_session)


async def provide_session_repository(db_session: AsyncSession) -> SessionRepositoryContract:
    return SessionRepository(db_session)


async def provide_session_service(
    session_repository: SessionRepositoryContract,
) -> SessionServiceContract:
    return SessionService(session_repository)


async def provide_password_hasher() -> PasswordHasher:
    return PasswordHasher()


async def provide_password_reset_token_repository(
    db_session: AsyncSession,
) -> PasswordResetTokenRepositoryContract:
    return PasswordResetTokenRepository(db_session)


async def provide_password_reset_token_hasher() -> PasswordResetTokenHasher:
    return PasswordResetTokenHasher()


async def provide_password_reset_mailer(settings: Settings) -> PasswordResetMailerContract:
    return SMTPPasswordResetMailer(
        SMTPConfig(
            host=settings.smtp_host,
            port=settings.smtp_port,
            from_address=settings.smtp_from_address,
            reset_url=settings.password_reset_link,
            username=settings.smtp_username,
            password=settings.smtp_password,
            use_tls=settings.smtp_use_tls,
            use_ssl=settings.smtp_use_ssl,
            timeout=settings.smtp_timeout,
        )
    )


async def provide_password_reset_service(
    user_repository: UserRepositoryContract,
    password_reset_token_repository: PasswordResetTokenRepositoryContract,
    session_service: SessionServiceContract,
    password_hasher: PasswordHasher,
    password_reset_token_hasher: PasswordResetTokenHasher,
    db_session: AsyncSession,
) -> PasswordResetServiceContract:
    return PasswordResetService(
        user_repository,
        password_reset_token_repository,
        session_service,
        password_hasher,
        db_session,
        password_reset_token_hasher,
    )


async def provide_auth_service(
    user_repository: UserRepositoryContract,
    session_service: SessionServiceContract,
    password_hasher: PasswordHasher,
    password_reset_token_repository: PasswordResetTokenRepositoryContract,
    db_session: AsyncSession,
) -> AuthServiceContract:
    return AuthService(
        user_repository,
        session_service,
        password_hasher,
        password_reset_token_repository,
        db_session,
    )


async def provide_current_user(
    request: Request,
    auth_service: AuthServiceContract,
) -> User | None:
    session_token = request.cookies.get(SESSION_COOKIE_NAME)

    if not session_token:
        return None

    return await auth_service.get_current_user(RawSessionToken(session_token))


async def provide_required_current_user(current_user: User | None) -> User:
    if current_user is None:
        raise NotAuthorizedException("not authenticated")

    return current_user


def provide_current_actor(current_user: User | None) -> Actor | None:
    return Actor.from_user(current_user) if current_user is not None else None


def provide_required_actor(current_actor: Actor | None) -> Actor:
    if current_actor is None:
        raise NotAuthorizedException("not authenticated")
    return current_actor


def get_auth_dependencies() -> dict[str, Provide]:
    return {
        "user_repository": Provide(provide_user_repository),
        "session_repository": Provide(provide_session_repository),
        "session_service": Provide(provide_session_service),
        "password_hasher": Provide(provide_password_hasher),
        "password_reset_token_repository": Provide(provide_password_reset_token_repository),
        "password_reset_token_hasher": Provide(provide_password_reset_token_hasher),
        "password_reset_mailer": Provide(provide_password_reset_mailer),
        "password_reset_service": Provide(provide_password_reset_service),
        "auth_service": Provide(provide_auth_service),
        "current_user": Provide(provide_current_user),
        "required_current_user": Provide(provide_required_current_user),
        "current_actor": Provide(provide_current_actor, sync_to_thread=False),
        "required_actor": Provide(provide_required_actor, sync_to_thread=False),
    }
