import ssl
from email.message import EmailMessage
from typing import cast
from urllib.parse import parse_qs, urlsplit

import pytest

from app.domain import RawPasswordResetToken
from app.services.password_reset_mailer import SMTPConfig, SMTPPasswordResetMailer


class RecordingSMTP:
    instances: list["RecordingSMTP"] = []

    def __init__(self, host: str, port: int, *, timeout: float) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout
        self.started_tls = False
        self.tls_context: ssl.SSLContext | None = None
        self.login_args: tuple[str, str] | None = None
        self.message: EmailMessage | None = None
        self.__class__.instances.append(self)

    def __enter__(self) -> "RecordingSMTP":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def starttls(self, *, context: ssl.SSLContext) -> None:
        self.started_tls = True
        self.tls_context = context

    def login(self, username: str, password: str) -> None:
        self.login_args = (username, password)

    def send_message(self, message: EmailMessage) -> None:
        self.message = message


class RecordingSMTPSSL(RecordingSMTP):
    def __init__(
        self,
        host: str,
        port: int,
        *,
        timeout: float,
        context: ssl.SSLContext,
    ) -> None:
        super().__init__(host, port, timeout=timeout)
        self.ssl_context = context


@pytest.mark.asyncio
async def test_smtp_mailer_sends_reset_link_without_network_dependencies(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    RecordingSMTP.instances = []
    monkeypatch.setattr("app.services.password_reset_mailer.smtplib.SMTP", RecordingSMTP)
    mailer = SMTPPasswordResetMailer(
        SMTPConfig(
            host="smtp.example.com",
            port=2525,
            from_address="no-reply@example.com",
            reset_url="https://example.com/reset?source=email",
            username="smtp-user",
            password="smtp-password",
        )
    )

    await mailer.send_password_reset(
        email="user@example.com", raw_token=RawPasswordResetToken("raw token+/")
    )

    smtp = RecordingSMTP.instances[0]
    assert (smtp.host, smtp.port, smtp.timeout) == ("smtp.example.com", 2525, 10)
    assert smtp.started_tls is True
    assert smtp.tls_context is not None
    assert smtp.tls_context.verify_mode == ssl.CERT_REQUIRED
    assert smtp.tls_context.check_hostname is True
    assert smtp.login_args == ("smtp-user", "smtp-password")
    assert smtp.message is not None
    assert smtp.message["From"] == "no-reply@example.com"
    assert smtp.message["To"] == "user@example.com"
    body = smtp.message.get_content()
    reset_link = next(line for line in body.splitlines() if line.startswith("https://"))
    parsed_link = urlsplit(reset_link)
    assert parse_qs(parsed_link.query) == {
        "source": ["email"],
        "token": ["raw token+/"],
    }


@pytest.mark.asyncio
async def test_smtp_ssl_uses_default_certificate_and_hostname_verification(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    RecordingSMTPSSL.instances = []
    monkeypatch.setattr(
        "app.services.password_reset_mailer.smtplib.SMTP_SSL",
        RecordingSMTPSSL,
    )
    mailer = SMTPPasswordResetMailer(
        SMTPConfig(
            host="smtp.example.com",
            from_address="no-reply@example.com",
            reset_url="https://example.com/reset",
            use_tls=False,
            use_ssl=True,
        )
    )

    await mailer.send_password_reset(
        email="user@example.com", raw_token=RawPasswordResetToken("raw-token")
    )

    smtp = cast(RecordingSMTPSSL, RecordingSMTPSSL.instances[0])
    assert smtp.ssl_context.verify_mode == ssl.CERT_REQUIRED
    assert smtp.ssl_context.check_hostname is True


@pytest.mark.asyncio
async def test_local_plaintext_smtp_does_not_create_tls_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    RecordingSMTP.instances = []
    monkeypatch.setattr("app.services.password_reset_mailer.smtplib.SMTP", RecordingSMTP)

    def fail_tls_context_creation() -> ssl.SSLContext:
        raise AssertionError("plaintext Mailpit must not create a TLS context")

    monkeypatch.setattr(
        "app.services.password_reset_mailer.ssl.create_default_context",
        fail_tls_context_creation,
    )
    mailer = SMTPPasswordResetMailer(
        SMTPConfig(
            host="127.0.0.1",
            port=1025,
            from_address="no-reply@localhost",
            reset_url="http://localhost/reset",
            use_tls=False,
        )
    )

    await mailer.send_password_reset(
        email="user@example.com", raw_token=RawPasswordResetToken("raw-token")
    )

    assert RecordingSMTP.instances[0].message is not None
    assert RecordingSMTP.instances[0].started_tls is False


def test_smtp_config_rejects_ambiguous_tls_modes() -> None:
    with pytest.raises(ValueError, match="cannot both be enabled"):
        SMTPConfig(
            host="smtp.example.com",
            from_address="no-reply@example.com",
            reset_url="https://example.com/reset",
            use_tls=True,
            use_ssl=True,
        )
