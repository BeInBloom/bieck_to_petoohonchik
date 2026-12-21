import logging
from traceback import walk_tb

from advanced_alchemy.extensions.litestar import (
    AsyncSessionConfig,
    SQLAlchemyAsyncConfig,
    SQLAlchemyPlugin,
)
from litestar import Litestar
from litestar.di import Provide
from litestar.exceptions import HTTPException
from litestar.logging import LoggingConfig
from litestar.middleware.logging import LoggingMiddlewareConfig
from litestar.types import ControllerRouterHandler, Middleware, Scope
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.db.engine import create_database_engine
from app.http.ad_upload_limit import AdImageRequestBodyLimitMiddleware
from app.http.controllers import (
    AdsController,
    AuthController,
    CategoriesController,
    CommentsController,
    HealthController,
    StaffCommentsController,
)
from app.http.providers import (
    get_ad_dependencies,
    get_auth_dependencies,
    get_category_dependencies,
    get_comment_dependencies,
)
from app.http.service_exception_mapper import handle_service_error, service_exception_mapper
from app.services.exceptions import ServiceError


async def log_server_error(exc: Exception, scope: Scope) -> None:
    if isinstance(exc, ServiceError):
        http_error = service_exception_mapper.to_http_exception(exc)
        if http_error is not None and http_error.status_code < 500:
            return
    elif isinstance(exc, HTTPException) and exc.status_code < 500:
        return

    # Never format exception messages, SQL parameters, source lines or locals.
    frames = [f"{frame.f_code.co_name}:{line}" for frame, line in walk_tb(exc.__traceback__)]
    logging.getLogger("app.http").error(
        "Server error %s in %s", type(exc).__name__, " -> ".join(frames)
    )


def get_logging_config() -> tuple[LoggingConfig, Middleware]:
    log_config = LoggingConfig(
        root={"level": "INFO", "handlers": ["queue_listener"]},
        loggers={"sqlalchemy": {"level": "WARNING"}},
        formatters={"standard": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"}},
        log_exceptions="never",
    )

    req_logging = LoggingMiddlewareConfig(
        logger_name="app.http",
        exclude=["/health"],
        request_log_fields=("method", "path"),
        response_log_fields=("status_code",),
    )

    return log_config, req_logging.middleware


def get_dependencies() -> dict[str, Provide]:
    return {
        **get_category_dependencies(),
        **get_ad_dependencies(),
        **get_comment_dependencies(),
        **get_auth_dependencies(),
    }


def get_handlers() -> list[ControllerRouterHandler]:
    return [
        HealthController,
        CategoriesController,
        AdsController,
        CommentsController,
        StaffCommentsController,
        AuthController,
    ]


def create_app(settings: Settings | None = None) -> Litestar:
    settings = settings or Settings()

    session_config = AsyncSessionConfig(expire_on_commit=False, class_=AsyncSession)
    alchemy_config = SQLAlchemyAsyncConfig(
        engine_instance=create_database_engine(settings.database_url),
        session_config=session_config,
        create_all=False,
        engine_dependency_key="db_engine",
        engine_app_state_key="db_engine",
    )
    alchemy_config.engine_dependency_key = alchemy_config.engine_app_state_key

    alchemy = SQLAlchemyPlugin(config=alchemy_config)

    (log_conf, log_middleware) = get_logging_config()

    app = Litestar(
        logging_config=log_conf,
        route_handlers=get_handlers(),
        plugins=[alchemy],
        dependencies={
            **get_dependencies(),
            "settings": Provide(lambda: settings, sync_to_thread=False),
        },
        after_exception=[log_server_error],
        exception_handlers={ServiceError: handle_service_error},
        middleware=[log_middleware, AdImageRequestBodyLimitMiddleware],
    )

    return app


app = create_app()
