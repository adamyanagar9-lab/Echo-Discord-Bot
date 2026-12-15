# Echo — Discord AI Friend

Echo is a Python Discord bot foundation for an on-demand AI friend. It uses Google Gemini for text responses and can play generated speech in a Discord voice channel.

## Current status

Implemented starter features:
- `!ask <question>` — ask Gemini.
- `!join` / `!leave` — join or leave the caller's voice channel.
- `!say <text>` — generate speech and play it in the connected voice channel.
- `!clear` — clear temporary per-channel conversation context.
- `!status` — check voice connection status.

Not implemented yet: receiving/transcribing live voice audio, spontaneous voice conversation, speaker identification, reliable interruption detection, persistent approved memories, and deployment automation.

## Requirements

- Python 3.11+
- FFmpeg available on PATH (for voice playback)
- Discord bot token
- Google Gemini API key

## Setup

1. Create a virtual environment and install dependencies with `pip install -r requirements.txt`.
2. Copy `.env.example` to `.env` and fill in the values locally.
3. Enable Message Content Intent in the Discord Developer Portal.
4. Invite Echo with View Channels, Send Messages, Read Message History, Connect, and Speak permissions.
5. Run `python main.py`.

Never commit `.env`, bot tokens, or API keys. Add secrets only through local environment variables or your hosting provider's secret settings.

## Privacy

- Echo does not save raw voice recordings.
- This starter does not listen to or transcribe voice-channel audio.
- Text context is temporary and lost when the process restarts.
- Speech text is sent to the configured text-to-speech service for processing.
- Tell call participants when an AI bot is present and obtain consent before enabling any future voice listening or transcription feature.
