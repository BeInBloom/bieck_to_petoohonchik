from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "litestar-bb-api"
    app_env: str = "dev"
    debug: bool = True
    session_cookie_secure: bool = False
    database_url: str = "postgresql+psycopg://pets:pets@127.0.0.1:5432/pets"
    media_root: Path = Path("var/media")
    frontend_url: str = "http://127.0.0.1:5173"
    password_reset_url: str | None = None
    smtp_host: str = "127.0.0.1"
    smtp_port: int = 1025
    smtp_from_address: str = "no-reply@localhost"
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_use_tls: bool = False
    smtp_use_ssl: bool = False
    smtp_timeout: float = 10

    @property
    def password_reset_link(self) -> str:
        if self.password_reset_url is not None:
            return self.password_reset_url
        return f"{self.frontend_url.rstrip('/')}/reset-password"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="APP_",
        extra="ignore",
    )
