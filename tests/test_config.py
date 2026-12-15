import pytest
from echo_bot.config import Settings

def test_settings_require_discord_token(monkeypatch):
    monkeypatch.setenv("DISCORD_TOKEN", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    with pytest.raises(RuntimeError, match="DISCORD_TOKEN"):
        Settings.from_env()

def test_settings_load_optional_ai_and_defaults(monkeypatch):
    monkeypatch.setenv("DISCORD_TOKEN", "test-token")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("COMMAND_PREFIX", raising=False)
    settings = Settings.from_env()
    assert settings.discord_token == "test-token"
    assert settings.gemini_api_key == ""
    assert settings.command_prefix == "!"
    assert settings.tts_voice == "en-US-GuyNeural"
