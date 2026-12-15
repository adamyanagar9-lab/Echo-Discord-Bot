from dataclasses import dataclass
import os
from dotenv import load_dotenv

@dataclass(frozen=True)
class Settings:
    discord_token: str
    gemini_api_key: str
    gemini_model: str = "gemini-2.5-flash"
    command_prefix: str = "!"
    tts_voice: str = "en-US-GuyNeural"
    tts_hindi_voice: str = "hi-IN-MadhurNeural"
    database_path: str = "data/echo.sqlite3"
    max_reply_chars: int = 1800

    @classmethod
    def from_env(cls):
        load_dotenv()
        token = os.getenv("DISCORD_TOKEN", "").strip()
        if not token or token.startswith("replace_with_"):
            raise RuntimeError("DISCORD_TOKEN is missing. Add it to your host's secret environment variables.")
        return cls(
            discord_token=token,
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip(),
            command_prefix=os.getenv("COMMAND_PREFIX", "!").strip() or "!",
            tts_voice=os.getenv("TTS_VOICE", "en-US-GuyNeural").strip() or "en-US-GuyNeural",
            tts_hindi_voice=os.getenv("TTS_HINDI_VOICE", "hi-IN-MadhurNeural").strip() or "hi-IN-MadhurNeural",
            database_path=os.getenv("DATABASE_PATH", "data/echo.sqlite3").strip(),
        )
