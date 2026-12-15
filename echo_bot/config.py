from dataclasses import dataclass
import os

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    discord_token: str
    gemini_api_key: str
    gemini_model: str = "gemini-2.5-flash"
    command_prefix: str = "!"

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        discord_token = os.getenv("DISCORD_TOKEN", "").strip()
        gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()
        missing = [
            name for name, value in (
                ("DISCORD_TOKEN", discord_token),
                ("GEMINI_API_KEY", gemini_api_key),
            ) if not value or value.startswith("replace_with_")
        ]
        if missing:
            raise RuntimeError(
                "Missing required environment variable(s): " + ", ".join(missing)
                + ". Set them in your local .env file or hosting secrets."
            )
        return cls(
            discord_token=discord_token,
            gemini_api_key=gemini_api_key,
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip(),
            command_prefix=os.getenv("COMMAND_PREFIX", "!").strip() or "!",
        )
