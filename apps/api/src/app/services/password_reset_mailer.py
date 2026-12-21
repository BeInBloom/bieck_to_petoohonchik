import asyncio
import smtplib
import ssl
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from email.message import EmailMessage
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from app.domain import RawPasswordResetToken


@dataclass(frozen=True)
class SMTPConfig:
    host: str
    from_address: str
    reset_url: str
    port: int = 587
    username: str | None = None
    password: str | None = field(default=None, repr=False)
    use_tls: bool = True
    use_ssl: bool = False
    timeout: float = 10

    def __post_init__(self) -> None:
        if self.use_tls and self.use_ssl:
            raise ValueError("use_tls and use_ssl cannot both be enabled")


class PasswordResetMailerContract(ABC):
    @abstractmethod
    async def send_password_reset(
        self, *, email: str, raw_token: RawPasswordResetToken
    ) -> None: ...


class SMTPPasswordResetMailer(PasswordResetMailerContract):
    def __init__(self, config: SMTPConfig) -> None:
        self._config = config

    async def send_password_reset(self, *, email: str, raw_token: RawPasswordResetToken) -> None:
        await asyncio.to_thread(self._send_message, email, raw_token)

    def _send_message(self, email: str, raw_token: RawPasswordResetToken) -> None:
        message = EmailMessage()
        message["From"] = self._config.from_address
        message["To"] = email
        message["Subject"] = "Password reset"
        message.set_content(
            "Use this link to reset your password:\n"
            f"{self._build_reset_url(raw_token)}\n\n"
            "If you did not request a password reset, ignore this email."
        )

        tls_context = (
            ssl.create_default_context() if self._config.use_tls or self._config.use_ssl else None
        )
        if self._config.use_ssl:
            smtp_client: smtplib.SMTP = smtplib.SMTP_SSL(
                self._config.host,
                self._config.port,
                timeout=self._config.timeout,
                context=tls_context,
            )
        else:
            smtp_client = smtplib.SMTP(
                self._config.host,
                self._config.port,
                timeout=self._config.timeout,
            )

        with smtp_client as smtp:
            if self._config.use_tls:
                smtp.starttls(context=tls_context)
            if self._config.username is not None:
                smtp.login(self._config.username, self._config.password or "")
            smtp.send_message(message)

    def _build_reset_url(self, raw_token: RawPasswordResetToken) -> str:
        parts = urlsplit(self._config.reset_url)
        query = [*parse_qsl(parts.query, keep_blank_values=True), ("token", raw_token)]
        return urlunsplit(parts._replace(query=urlencode(query)))
