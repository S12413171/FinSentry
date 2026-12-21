"""Smoke tests for environment-backed settings."""

from finsentry.config import Settings


def test_settings_accept_explicit_local_configuration() -> None:
    settings = Settings(
        _env_file=None,
        environment="test",
        database_url="sqlite:///:memory:",
        policy_version="test-policy-v1",
        log_level="WARNING",
    )

    assert settings.environment == "test"
    assert settings.database_url == "sqlite:///:memory:"
    assert settings.policy_version == "test-policy-v1"
    assert settings.log_level == "WARNING"
