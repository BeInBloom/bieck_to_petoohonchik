from app.config import Settings


def test_settings_read_database_url_from_environment(monkeypatch) -> None:
    database_url = "postgresql+psycopg://pets:pets@127.0.0.1:5432/pets_test"
    monkeypatch.setenv("APP_DATABASE_URL", database_url)

    assert Settings().database_url == database_url
