import pytest
from pydantic import ValidationError

from app.config import Settings


def make_settings(**values: object) -> Settings:
    return Settings(**{"_env_file": None, **values})


def test_settings_read_database_url_from_environment(monkeypatch) -> None:
    database_url = "postgresql+psycopg://pets:pets@127.0.0.1:5432/pets_test"
    monkeypatch.setenv("APP_DATABASE_URL", database_url)

    assert Settings().database_url == database_url


@pytest.mark.parametrize("env", ["dev", "test", "prod"])
def test_settings_read_app_env(monkeypatch, env: str) -> None:
    monkeypatch.setenv("APP_ENV", env)
    assert make_settings().app_env == env
    assert make_settings(app_env="dev").app_env == "dev"


def test_settings_ignore_double_prefixed_app_env(monkeypatch) -> None:
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.setenv("APP_APP_ENV", "prod")
    assert make_settings().app_env == "dev"


def test_settings_keep_mailpit_defaults() -> None:
    settings = make_settings()

    assert settings.smtp_host == "127.0.0.1"
    assert settings.smtp_port == 1025
    assert settings.smtp_use_tls is False
    assert settings.smtp_use_ssl is False
    assert settings.smtp_timeout == 10
    assert settings.password_reset_link == "http://127.0.0.1:5173/reset-password"


def test_settings_reject_unknown_app_env() -> None:
    with pytest.raises(ValidationError, match="app_env"):
        make_settings(app_env="staging")


@pytest.mark.parametrize("port", [-1, 0, 65536])
def test_settings_reject_smtp_port_outside_valid_range(port: int) -> None:
    with pytest.raises(ValidationError, match="smtp_port"):
        make_settings(smtp_port=port)


@pytest.mark.parametrize("timeout", [-1, 0])
def test_settings_reject_non_positive_smtp_timeout(timeout: float) -> None:
    with pytest.raises(ValidationError, match="smtp_timeout"):
        make_settings(smtp_timeout=timeout)


def test_settings_reject_ambiguous_smtp_security() -> None:
    with pytest.raises(ValidationError, match="cannot both be enabled"):
        make_settings(smtp_use_tls=True, smtp_use_ssl=True)


@pytest.mark.parametrize("url", ["not-a-url", "ftp://example.com/reset"])
def test_settings_reject_non_http_frontend_url(url: str) -> None:
    with pytest.raises(ValidationError, match="frontend_url"):
        make_settings(frontend_url=url)


@pytest.mark.parametrize("url", ["not-a-url", "ftp://example.com/reset"])
def test_settings_reject_non_http_password_reset_url(url: str) -> None:
    with pytest.raises(ValidationError, match="password_reset_url"):
        make_settings(password_reset_url=url)


def test_password_reset_link_converts_urls_to_strings() -> None:
    settings = make_settings(
        frontend_url="https://example.com/app/",
        password_reset_url="https://example.com/account/reset",
    )

    assert settings.password_reset_link == "https://example.com/account/reset"
    assert isinstance(settings.password_reset_link, str)

    default_link_settings = make_settings(frontend_url="https://example.com/app/")
    assert default_link_settings.password_reset_link == "https://example.com/app/reset-password"


def test_settings_are_frozen() -> None:
    settings = make_settings()

    with pytest.raises(ValidationError, match="frozen"):
        settings.smtp_host = "smtp.example.com"
