# Echo — Discord AI Friend

Echo is a cloud-hosted Discord companion with text chat, optional voice-channel conversation, speech playback, and explicitly saved per-user memories.

## Capabilities

- Gemini chat with short per-user temporary context.
- Join and leave Discord voice channels on demand.
- Optional live voice reception and speech transcription using discord-ext-voice-recv.
- Voice processing is off by default for each person; each member must opt in with !voiceconsent and can opt out with !voiceoptout.
- Generated speech playback using Edge TTS and a configurable male voice.
- Stop playback with !stop; incoming voice activity interrupts current playback.
- Explicit memory controls: !remember, !memories, !forget, and !forgetall.
- SQLite memory persistence; temporary chat history is not persisted.
- Docker image for cloud/container hosting.

## Important voice compatibility note

discord-ext-voice-recv is an alpha/experimental package and is not feature-complete. Discord's newer DAVE voice encryption can also affect third-party receive extensions. This project uses the documented receive API and deliberately does not patch Discord's encryption implementation. A green CI run proves imports and unit tests, not a live Discord voice session. Test voice reception in a private test server before relying on it.

If the receive extension cannot connect or decode audio, text chat and speech playback remain available. Do not enable voice processing for a group until live reception has been tested.

## Requirements and setup

- Python 3.11+
- FFmpeg on PATH for voice playback
- Discord bot token
- Gemini API key for AI replies and transcription
- Discord Message Content and Voice State intents enabled
- Bot permissions: View Channels, Send Messages, Read Message History, Connect, Speak

1. Create a Discord application and bot. Invite it only to servers where members know it is an AI bot.
2. Enable Message Content Intent in the Discord Developer Portal.
3. Copy .env.example to .env and set DISCORD_TOKEN and GEMINI_API_KEY.
4. Install FFmpeg and dependencies with python -m pip install --pre -r requirements.txt.
5. Start Echo with python main.py.

Never commit .env, bot tokens, or API keys. Set secrets in the hosting provider's secret manager. Mount persistent storage at /app/data so memories survive container replacement.

## Commands

| Command | Purpose |
|---|---|
| !ask <message> | Text conversation |
| !join / !leave | Join or leave voice |
| !voiceconsent | Opt in to voice processing for this session |
| !voiceoptout | Opt out of voice processing |
| !say <text> | Speak supplied text |
| !stop | Stop current speech |
| !remember <fact> | Save a fact explicitly |
| !memories | List your saved memories |
| !forget <id> | Delete one of your memories |
| !forgetall | Delete all your memories in this server |
| !clear | Clear temporary conversation context |
| !status / !help | Status and help |

## Privacy

- Voice processing requires each speaker's explicit opt-in and resets when Echo leaves.
- Echo processes short speech segments for transcription and replies; raw audio is not intentionally written to disk.
- Explicit memories are stored in SQLite and scoped to the user and server. Users can inspect and delete their own memories.
- Temporary chat context exists only in process memory and is cleared on restart or with !clear.
- Speech is sent to the configured Gemini service; generated speech is sent to Edge TTS. Review provider terms and privacy practices before use.
- Tell everyone that Echo is an AI bot and explain voice processing before anyone opts in.

## Container hosting

Build with docker build -t echo-discord-bot . and run with secrets plus a persistent volume mounted at /app/data. The cloud host must support a long-running worker and outbound Discord voice UDP traffic; static website hosting is unsuitable.
