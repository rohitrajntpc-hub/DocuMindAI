import pytest

from app.settings import Settings


def test_database_password_is_redacted_in_settings_diagnostics(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    password = "qa-only-database-password"
    monkeypatch.setenv("POSTGRES_PASSWORD", password)
    settings = Settings()

    assert settings.database_url.password == password
    if password in repr(settings) or password in str(settings.model_dump()):
        pytest.fail("Settings diagnostics expose the configured database password", pytrace=False)
