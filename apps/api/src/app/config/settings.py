from pathlib import Path
from typing import Literal, Self

from pydantic import AliasChoices, AnyHttpUrl, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: Literal["dev", "test", "prod"] = Field(
        default="dev", validation_alias=AliasChoices("APP_ENV", "app_env")
    )
    session_cookie_secure: bool = False
    database_url: str = "postgresql+psycopg://pets:pets@127.0.0.1:5432/pets"
    media_root: Path = Path("var/media")
    frontend_url: AnyHttpUrl = AnyHttpUrl("http://127.0.0.1:5173")
    password_reset_url: AnyHttpUrl | None = None
    smtp_host: str = "127.0.0.1"
    smtp_port: int = Field(default=1025, ge=1, le=65535)
    smtp_from_address: str = "no-reply@localhost"
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_use_tls: bool = False
    smtp_use_ssl: bool = False
    smtp_timeout: float = Field(default=10, gt=0)

    @model_validator(mode="after")
    def validate_smtp_security(self) -> Self:
        if self.smtp_use_tls and self.smtp_use_ssl:
            raise ValueError("smtp_use_tls and smtp_use_ssl cannot both be enabled")
        return self

    @property
    def password_reset_link(self) -> str:
        if self.password_reset_url is not None:
            return str(self.password_reset_url)
        return f"{str(self.frontend_url).rstrip('/')}/reset-password"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="APP_",
        extra="ignore",
        frozen=True,
    )
