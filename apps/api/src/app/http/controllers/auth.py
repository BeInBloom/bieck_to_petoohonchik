import logging
from typing import Annotated

from litestar import Controller, Request, Response, get, post
from litestar.background_tasks import BackgroundTask
from litestar.datastructures.cookie import Cookie
from litestar.exceptions import NotAuthorizedException
from litestar.params import Dependency
from litestar.status_codes import (
    HTTP_200_OK,
    HTTP_201_CREATED,
    HTTP_202_ACCEPTED,
    HTTP_204_NO_CONTENT,
)

from app.config import Settings
from app.domain import User
from app.http.schemas.auth import (
    AuthResponse,
    LoginRequest,
    PasswordChangeRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RegisterRequest,
    UserRead,
)
from app.http.service_exception_mapper import service_exception_mapper
from app.services.auth_service import AuthServiceContract
from app.services.exceptions import ServiceError
from app.services.password_reset_mailer import PasswordResetMailerContract
from app.services.password_reset_service import PasswordResetEmail, PasswordResetServiceContract


class AuthController(Controller):
    SESSION_COOKIE_NAME = "session"
    SESSION_COOKIE_PATH = "/"

    path = "/auth"

    @post("/register", status_code=HTTP_201_CREATED)
    async def register(
        self,
        data: RegisterRequest,
        settings: Annotated[Settings, Dependency(skip_validation=True)],
        auth_service: Annotated[AuthServiceContract, Dependency(skip_validation=True)],
    ) -> Response[AuthResponse]:
        try:
            result = await auth_service.register(
                email=data.email,
                display_name=data.display_name,
                password=data.password,
            )
        except ServiceError as error:
            service_exception_mapper.raise_http_exception(error)

        return Response(
            AuthResponse(user=UserRead.validate_value(result.user)),
            status_code=HTTP_201_CREATED,
            cookies=[self._build_session_cookie(settings, result.session_token)],
        )

    @post("/login", status_code=HTTP_200_OK)
    async def login(
        self,
        data: LoginRequest,
        settings: Annotated[Settings, Dependency(skip_validation=True)],
        auth_service: Annotated[AuthServiceContract, Dependency(skip_validation=True)],
    ) -> Response[AuthResponse]:
        try:
            result = await auth_service.login(
                email=data.email,
                password=data.password,
            )
        except ServiceError as error:
            service_exception_mapper.raise_http_exception(error)

        return Response(
            AuthResponse(user=UserRead.validate_value(result.user)),
            status_code=HTTP_200_OK,
            cookies=[self._build_session_cookie(settings, result.session_token)],
        )

    @post("/logout", status_code=HTTP_204_NO_CONTENT)
    async def logout(
        self,
        request: Request,
        settings: Annotated[Settings, Dependency(skip_validation=True)],
        auth_service: Annotated[AuthServiceContract, Dependency(skip_validation=True)],
    ) -> Response[None]:
        session_token = request.cookies.get(self.SESSION_COOKIE_NAME)

        if session_token:
            await auth_service.logout(session_token)

        return Response(
            None,
            status_code=HTTP_204_NO_CONTENT,
            cookies=[self._build_session_cookie(settings)],
        )

    @get("/me", status_code=HTTP_200_OK)
    async def me(
        self,
        required_current_user: Annotated[User, Dependency(skip_validation=True)],
    ) -> UserRead:
        return UserRead.validate_value(required_current_user)

    @post("/password/change", status_code=HTTP_204_NO_CONTENT)
    async def change_password(
        self,
        data: PasswordChangeRequest,
        request: Request,
        required_current_user: Annotated[User, Dependency(skip_validation=True)],
        auth_service: Annotated[AuthServiceContract, Dependency(skip_validation=True)],
    ) -> Response[None]:
        session_token = request.cookies.get(self.SESSION_COOKIE_NAME)
        if not session_token:
            raise NotAuthorizedException("not authenticated")

        try:
            await auth_service.change_password(
                user_id=required_current_user.id,
                current_session_token=session_token,
                current_password=data.current_password,
                new_password=data.new_password,
            )
        except ServiceError as error:
            service_exception_mapper.raise_http_exception(error)

        return Response(None, status_code=HTTP_204_NO_CONTENT)

    @post("/password/reset", status_code=HTTP_202_ACCEPTED)
    async def request_password_reset(
        self,
        data: PasswordResetRequest,
        password_reset_service: Annotated[
            PasswordResetServiceContract, Dependency(skip_validation=True)
        ],
        password_reset_mailer: Annotated[
            PasswordResetMailerContract, Dependency(skip_validation=True)
        ],
    ) -> Response[bytes]:
        message = await password_reset_service.request_reset(email=data.email)
        task = (
            BackgroundTask(_deliver_reset_email, password_reset_mailer, message)
            if message
            else None
        )
        return Response(b"", status_code=HTTP_202_ACCEPTED, background=task)

    @post("/password/reset/confirm", status_code=HTTP_204_NO_CONTENT)
    async def confirm_password_reset(
        self,
        data: PasswordResetConfirmRequest,
        password_reset_service: Annotated[
            PasswordResetServiceContract, Dependency(skip_validation=True)
        ],
    ) -> Response[None]:
        try:
            await password_reset_service.reset_password(
                raw_token=data.token,
                new_password=data.new_password,
            )
        except ServiceError as error:
            service_exception_mapper.raise_http_exception(error)

        return Response(None, status_code=HTTP_204_NO_CONTENT)

    def _build_session_cookie(self, settings: Settings, session_token: str = "") -> Cookie:
        return Cookie(
            key=self.SESSION_COOKIE_NAME,
            value=session_token,
            httponly=True,
            secure=settings.session_cookie_secure,
            samesite="lax",
            path=self.SESSION_COOKIE_PATH,
            max_age=None if session_token else 0,
        )


async def _deliver_reset_email(
    mailer: PasswordResetMailerContract, message: PasswordResetEmail
) -> None:
    try:
        await mailer.send_password_reset(email=message.email, raw_token=message.raw_token)
    except Exception as error:
        # SMTP errors may contain the recipient, message body or reset link.
        logging.getLogger(__name__).error(
            "Password reset delivery failed (%s)", type(error).__name__
        )
