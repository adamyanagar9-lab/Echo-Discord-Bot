import pytest

from echo_bot.config import Settings


def test_settings_require_secrets(monkeypatch):
    monkeypatch.setenv("DISCORD_TOKEN", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    with pytest.raises(RuntimeError, match="DISCORD_TOKEN"):
        Settings.from_env()


def test_settings_load_values(monkeypatch):
    monkeypatch.setenv("DISCORD_TOKEN", "discord-test-token")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-key")
    monkeypatch.setenv("GEMINI_MODEL", "test-model")
    monkeypatch.setenv("COMMAND_PREFIX", "?")
    settings = Settings.from_env()
    assert settings.discord_token == "discord-test-token"
    assert settings.gemini_api_key == "gemini-test-key"
    assert settings.gemini_model == "test-model"
    assert settings.command_prefix == "?"
