from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "litestar-bb-api"
    app_env: str = "dev"
    debug: bool = True
    session_cookie_secure: bool = False
    database_url: str = "postgresql+psycopg://pets:pets@127.0.0.1:5432/pets"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="APP_",
        extra="ignore",
    )
