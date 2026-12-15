from __future__ import annotations
import asyncio
import logging
import os
import tempfile
import time
from collections import defaultdict

import discord
import edge_tts
from discord.ext import commands
from google import genai
from google.genai import types

from .audio import SpeakerAudioSink
from .config import Settings
from .memory import MemoryStore
from .voice_intent import extract_wake_prompt

try:
    from discord.ext import voice_recv
except ImportError:
    voice_recv = None

log = logging.getLogger("echo")

# discord-ext-voice-recv currently decodes the outer Discord transport layer,
# but Discord voice also uses DAVE end-to-end encryption. Install the receive
# compatibility patch before any voice client is connected.
try:
    import voice_recv_dave
    voice_recv_dave.install()
except Exception:
    voice_recv_dave = None
    log.exception("DAVE voice receive compatibility could not be initialized")
else:
    log.info("DAVE voice receive compatibility initialized")
SYSTEM_PROMPT = (
    "You are Echo, a chaotic but considerate Discord friend. Be witty, playful and natural, "
    "but never cruel, harassing, or dominating. Keep spoken replies short and easy to understand. "
    "Understand and respond fluently in English, Hindi, and Hinglish (Hindi-English code-switching), "
    "including Hindi written in Devanagari and Hinglish written in Latin letters. "
    "Reply in the same language and conversational style the speaker used; for mixed speech, "
    "a natural Hindi-English mix is welcome. For Hindi or Hinglish replies, write Hindi words "
    "in Devanagari and keep English words in Latin letters so speech output pronounces both well. "
    "Do not translate unnecessarily or treat Hinglish as malformed English. "
    "Do not claim to perform actions outside Discord."
)

def create_bot(settings: Settings) -> commands.Bot:
    intents = discord.Intents.default()
    intents.message_content = True
    intents.voice_states = True
    bot = commands.Bot(command_prefix=settings.command_prefix, intents=intents,
                       help_command=None, case_insensitive=True)
    memory = MemoryStore(settings.database_path)
    ai = genai.Client(api_key=settings.gemini_api_key) if settings.gemini_api_key else None
    conversations = defaultdict(list)
    consented = defaultdict(set)
    locks = defaultdict(asyncio.Lock)
    last_voice_reply = {}
    wake_until = {}
    last_ambient_attempt = {}

    async def generate_text(prompt, history, memories=""):
        if ai is None:
            raise RuntimeError("Gemini is not configured. Add GEMINI_API_KEY to host secrets.")
        transcript = "\n".join(
            ("Echo: " if role == "model" else "Friend: ") + text for role, text in history[-12:]
        )
        saved = "\nSaved user-approved memories:\n" + memories if memories else ""
        request = f"{SYSTEM_PROMPT}{saved}\nRecent conversation:\n{transcript}\nFriend: {prompt}\nEcho:"
        result = await ai.aio.models.generate_content(model=settings.gemini_model, contents=request)
        answer = (getattr(result, "text", None) or "").strip()
        if not answer:
            raise RuntimeError("The AI returned an empty response.")
        return answer[:settings.max_reply_chars]

    async def transcribe(wav_bytes):
        if ai is None:
            return ""
        result = await ai.aio.models.generate_content(
            model=settings.gemini_model,
            contents=[
                types.Part.from_bytes(data=wav_bytes, mime_type="audio/wav"),
                "Transcribe the speech accurately in English, Hindi, or Hinglish. The speaker may "
                "switch between Hindi and English in the same sentence. Preserve the words and "
                "code-switching; do not translate. Hindi may be written in Devanagari, while "
                "Hinglish may be written in Latin letters (for example: 'Echo meri awaaj aa ri hai'). "
                "Recognize the spoken wake word Echo even if speech recognition renders it as "
                "'इको', 'एको', 'ईको', 'ऐको', or 'eko'. Return only the transcript. If speech is "
                "unclear, return an empty response.",
            ],
        )
        return (getattr(result, "text", None) or "").strip()[:1200]

    async def speak(guild, text):
        voice = guild.voice_client
        if not voice or not voice.is_connected():
            return
        if voice.is_playing():
            voice.stop()
        path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as temp:
                path = temp.name
            has_hindi_script = any("\u0900" <= char <= "\u097f" for char in text)
            selected_voice = settings.tts_hindi_voice if has_hindi_script else settings.tts_voice
            await edge_tts.Communicate(text[:settings.max_reply_chars], voice=selected_voice).save(path)
            finished = asyncio.Event()
            def after(error):
                if error:
                    log.error("Discord playback failed: %s", error)
                try:
                    bot.loop.call_soon_threadsafe(finished.set)
                except RuntimeError:
                    pass
            voice.play(discord.FFmpegPCMAudio(path), after=after)
            await asyncio.wait_for(finished.wait(), timeout=180)
        except asyncio.TimeoutError:
            if voice.is_playing():
                voice.stop()
            log.warning("Speech playback timed out")
        except Exception:
            log.exception("Speech generation/playback failed")
        finally:
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    log.warning("Could not remove temporary speech file")

    async def process_voice(guild_id, user_id, wav_bytes):
        guild = bot.get_guild(guild_id)
        if guild is None or user_id not in consented[guild_id] or ai is None:
            return
        key = (guild_id, user_id)
        now = time.monotonic()
        if now - last_voice_reply.get(key, 0) < 1.5:
            return
        last_voice_reply[key] = now
        async with locks[key]:
            try:
                words = await transcribe(wav_bytes)
                if len(words) < 2:
                    return

                history = conversations[key]
                direct_prompt = extract_wake_prompt(words)
                if direct_prompt is not None:
                    wake_until[key] = time.monotonic() + 35
                    prompt = direct_prompt or "A friend just called your name. Say you're here and ask what they need."
                elif time.monotonic() < wake_until.get(key, 0):
                    wake_until[key] = time.monotonic() + 35
                    prompt = words
                else:
                    ambient_now = time.monotonic()
                    if ambient_now - last_ambient_attempt.get(key, 0) < 90:
                        return
                    last_ambient_attempt[key] = ambient_now
                    prompt = (
                        "This is an ambient conversation, not a message addressed to you. Usually return "
                        "exactly [SILENCE]. Only make a brief, friendly, relevant joke or comment if there "
                        "is an obvious natural opening and it will not interrupt, derail, or embarrass anyone. "
                        "Never comment on sensitive, serious, private, or emotional statements. "
                        "Return exactly [SILENCE] otherwise. The heard speech was: " + words
                    )

                answer = await generate_text(prompt, history, memory.context_for(user_id, guild_id))
                if answer.strip().upper() in {"[SILENCE]", "SILENCE"}:
                    return
                history.extend([("user", words), ("model", answer)])
                del history[:-24]
                await speak(guild, answer)
            except Exception:
                log.exception("Live voice turn failed")

    def start_listener(guild):
        voice = guild.voice_client
        if voice_recv is None or voice_recv_dave is None or not voice or not voice.is_connected():
            return False
        if voice.is_listening():
            return True
        def interrupt():
            current = guild.voice_client
            if current and current.is_playing():
                current.stop()
        async def segment(user_id, wav_bytes):
            await process_voice(guild.id, user_id, wav_bytes)
        sink = SpeakerAudioSink(
            bot.loop, segment,
            lambda user_id: user_id in consented[guild.id],
            interrupt,
        )
        voice.listen(sink)
        return True

    @bot.event
    async def on_ready():
        log.info("Echo connected as %s (guilds=%s)", bot.user, len(bot.guilds))

    @bot.event
    async def on_command_error(ctx, error):
        if isinstance(error, commands.CommandNotFound):
            return
        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.reply("That command needs an argument. Try !help.", mention_author=False)
            return
        if isinstance(error, commands.CommandOnCooldown):
            await ctx.reply("Give me a second.", mention_author=False)
            return
        log.error("Command failed", exc_info=(type(error), error, error.__traceback__))
        await ctx.reply("That command failed. Check the bot logs for details.", mention_author=False)

    @bot.command(name="help")
    async def help_command(ctx):
        await ctx.reply(
            "**Echo commands**\n"
            " !ask <message> â€” chat with Echo\n"
            " !join / !leave â€” join or leave voice\n"
            " !voiceconsent / !voiceoptout â€” control your voice processing\n"
            " !say <text> â€” speak text in voice\n"
            " !stop â€” stop current speech\n"
            " !remember <fact> â€” explicitly save a memory\n"
            " !memories / !forget <id> / !forgetall â€” manage memories\n"
            " !clear â€” clear temporary chat context\n"
            " !status â€” show connection status",
            mention_author=False,
        )

    @bot.command(name="ask")
    @commands.cooldown(3, 8, commands.BucketType.user)
    async def ask(ctx, *, prompt: str):
        if ai is None:
            await ctx.reply("AI is not configured. Add GEMINI_API_KEY to host secrets.", mention_author=False)
            return
        guild_id = ctx.guild.id if ctx.guild else 0
        key = (guild_id, ctx.author.id)
        async with locks[key]:
            try:
                history = conversations[key]
                saved = memory.context_for(ctx.author.id, guild_id) if ctx.guild else ""
                answer = await generate_text(prompt[:3000], history, saved)
                history.extend([("user", prompt[:3000]), ("model", answer)])
                del history[:-24]
                await ctx.reply(answer, mention_author=False)
            except Exception:
                log.exception("Text AI request failed")
                await ctx.reply("Gemini is unavailable right now. Try again shortly.", mention_author=False)

    @bot.command(name="join")
    async def join(ctx):
        if not ctx.guild or not getattr(ctx.author, "voice", None) or not ctx.author.voice.channel:
            await ctx.reply("Join a voice channel first.", mention_author=False)
            return
        if voice_recv is None:
            await ctx.reply("Voice reception is not installed. Text chat and speech playback remain available.", mention_author=False)
            return
        try:
            channel = ctx.author.voice.channel
            if ctx.guild.voice_client and ctx.guild.voice_client.is_connected():
                await ctx.guild.voice_client.move_to(channel)
            else:
                await channel.connect(cls=voice_recv.VoiceRecvClient)
            await ctx.reply(
                "I'm in. Voice processing stays OFF until each person opts in with !voiceconsent. "
                "Use !leave to disconnect.",
                mention_author=False,
            )
        except Exception:
            log.exception("Voice join failed")
            await ctx.reply("I couldn't join. Check my Connect and Speak permissions.", mention_author=False)

    @bot.command(name="leave")
    async def leave(ctx):
        if ctx.guild and ctx.guild.voice_client:
            try:
                if voice_recv and ctx.guild.voice_client.is_listening():
                    ctx.guild.voice_client.stop_listening()
                await ctx.guild.voice_client.disconnect(force=True)
                consented[ctx.guild.id].clear()
                await ctx.reply("Left voice. Voice consent has been reset.", mention_author=False)
            except Exception:
                log.exception("Voice disconnect failed")
                await ctx.reply("I couldn't disconnect cleanly.", mention_author=False)
        else:
            await ctx.reply("I'm not in a voice channel.", mention_author=False)

    @bot.command(name="voiceconsent")
    async def voice_consent(ctx):
        if not ctx.guild or not ctx.guild.voice_client:
            await ctx.reply("Use !join first.", mention_author=False)
            return
        consented[ctx.guild.id].add(ctx.author.id)
        try:
            started = start_listener(ctx.guild)
        except Exception:
            log.exception("Voice listener failed to start")
            started = False
        if not started:
            consented[ctx.guild.id].discard(ctx.author.id)
            await ctx.reply("Voice reception could not start on this host.", mention_author=False)
            return
        await ctx.reply(
            "Voice processing enabled for you for this session. Use !voiceoptout to stop. "
            "Short speech segments are processed for replies; raw audio is not saved.",
            mention_author=False,
        )

    @bot.command(name="voiceoptout")
    async def voice_optout(ctx):
        if ctx.guild:
            consented[ctx.guild.id].discard(ctx.author.id)
            await ctx.reply("Voice processing disabled for you.", mention_author=False)

    @bot.command(name="say")
    async def say(ctx, *, text: str):
        if not ctx.guild or not ctx.guild.voice_client:
            await ctx.reply("Use !join first.", mention_author=False)
            return
        await speak(ctx.guild, text)
        await ctx.reply("Finished.", mention_author=False)

    @bot.command(name="stop")
    async def stop(ctx):
        if ctx.guild and ctx.guild.voice_client and ctx.guild.voice_client.is_playing():
            ctx.guild.voice_client.stop()
            await ctx.reply("Stopped.", mention_author=False)
        else:
            await ctx.reply("I'm not speaking right now.", mention_author=False)

    @bot.command(name="remember")
    async def remember(ctx, *, content: str):
        if not ctx.guild:
            await ctx.reply("Use this in a server so memories stay scoped to that server.", mention_author=False)
            return
        try:
            item_id = memory.remember(ctx.author.id, ctx.guild.id, content)
            await ctx.reply(f"Saved memory #{item_id}. Use !memories or !forget {item_id} to manage it.", mention_author=False)
        except ValueError as exc:
            await ctx.reply(str(exc), mention_author=False)

    @bot.command(name="memories")
    async def memories(ctx):
        if not ctx.guild:
            return
        items = memory.list_for(ctx.author.id, ctx.guild.id)
        if not items:
            await ctx.reply("You haven't saved any memories here.", mention_author=False)
            return
        await ctx.reply("**Your saved memories**\n" + "\n".join(
            f"#{item['id']} {item['content']}" for item in items
        ), mention_author=False)

    @bot.command(name="forget")
    async def forget(ctx, memory_id: int):
        if ctx.guild:
            removed = memory.forget(ctx.author.id, ctx.guild.id, memory_id)
            await ctx.reply("Memory deleted." if removed else "I couldn't find that memory.", mention_author=False)

    @bot.command(name="forgetall")
    async def forget_all(ctx):
        if ctx.guild:
            count = memory.clear(ctx.author.id, ctx.guild.id)
            await ctx.reply(f"Deleted {count} saved memories.", mention_author=False)

    @bot.command(name="clear")
    async def clear(ctx):
        conversations.pop((ctx.guild.id if ctx.guild else 0, ctx.author.id), None)
        await ctx.reply("Temporary conversation context cleared.", mention_author=False)

    @bot.command(name="status")
    async def status(ctx):
        connected = bool(ctx.guild and ctx.guild.voice_client and ctx.guild.voice_client.is_connected())
        listening = bool(connected and voice_recv and ctx.guild.voice_client.is_listening())
        consent = bool(ctx.guild and ctx.author.id in consented[ctx.guild.id])
        await ctx.reply(
            f"Online. Voice connected: {'yes' if connected else 'no'}. "
            f"Receiving: {'yes' if listening else 'no'}. Your voice consent: {'on' if consent else 'off'}.",
            mention_author=False,
        )

    return bot
