from __future__ import annotations

import asyncio
import logging
import os
import tempfile
from collections import defaultdict
from typing import DefaultDict

import discord
import edge_tts
from discord.ext import commands
from google import genai

from .config import Settings

log = logging.getLogger("echo")
SYSTEM_INSTRUCTION = (
    "You are Echo, a chaotic but considerate Discord friend. "
    "Be witty and conversational without being cruel or harassing people. "
    "Keep replies reasonably concise and do not dominate conversations."
)


def create_bot(settings: Settings) -> commands.Bot:
    intents = discord.Intents.default()
    intents.message_content = True
    intents.voice_states = True

    bot = commands.Bot(
        command_prefix=settings.command_prefix,
        intents=intents,
        help_command=None,
    )
    gemini = genai.Client(api_key=settings.gemini_api_key)
    channel_context: DefaultDict[int, list[dict[str, object]]] = defaultdict(list)

    async def generate_reply(channel_id: int, prompt: str) -> str:
        history = channel_context[channel_id]
        contents = history[-12:] + [
            {"role": "user", "parts": [{"text": prompt}]}
        ]
        response = await asyncio.to_thread(
            gemini.models.generate_content,
            model=settings.gemini_model,
            contents=contents,
            config={"system_instruction": SYSTEM_INSTRUCTION},
        )
        answer = (getattr(response, "text", None) or "").strip()
        if not answer:
            return "I couldn't produce a response that time. Try again."

        history.extend([
            {"role": "user", "parts": [{"text": prompt}]},
            {"role": "model", "parts": [{"text": answer}]},
        ])
        del history[:-20]
        return answer

    @bot.event
    async def on_ready() -> None:
        log.info("Echo connected as %s", bot.user)

    @bot.command(name="help")
    async def help_command(ctx: commands.Context) -> None:
        await ctx.reply(
            "**Echo commands**\n"
            "`!ask <question>` — ask Gemini\n"
            "`!join` / `!leave` — join or leave your voice channel\n"
            "`!say <text>` — speak in the connected voice channel\n"
            "`!clear` — clear temporary chat context\n"
            "`!status` — show connection status",
            mention_author=False,
        )

    @bot.command(name="ask")
    async def ask(ctx: commands.Context, *, prompt: str) -> None:
        if not prompt.strip():
            await ctx.reply("Give me something to think about.", mention_author=False)
            return
        async with ctx.typing():
            try:
                answer = await generate_reply(ctx.channel.id, prompt)
            except Exception:
                log.exception("Gemini request failed")
                await ctx.reply(
                    "Gemini is unavailable right now. Try again shortly.",
                    mention_author=False,
                )
                return
        await ctx.reply(answer[:1900], mention_author=False)

    @bot.command(name="join")
    async def join(ctx: commands.Context) -> None:
        if not ctx.author.voice or not ctx.author.voice.channel:
            await ctx.reply("Join a voice channel first.", mention_author=False)
            return
        channel = ctx.author.voice.channel
        try:
            if ctx.voice_client and ctx.voice_client.is_connected():
                await ctx.voice_client.move_to(channel)
            else:
                await channel.connect()
            await ctx.reply(
                f"Joined **{channel.name}**. I can play speech, but live voice listening isn't implemented yet.",
                mention_author=False,
            )
        except Exception:
            log.exception("Voice connection failed")
            await ctx.reply(
                "I couldn't join that voice channel. Check my Connect and Speak permissions.",
                mention_author=False,
            )

    @bot.command(name="leave")
    async def leave(ctx: commands.Context) -> None:
        if ctx.voice_client:
            await ctx.voice_client.disconnect()
            await ctx.reply("Left the voice channel.", mention_author=False)
        else:
            await ctx.reply("I'm not in a voice channel.", mention_author=False)

    @bot.command(name="say")
    async def say(ctx: commands.Context, *, text: str) -> None:
        voice = ctx.voice_client
        if not voice or not voice.is_connected():
            await ctx.reply("Use `!join` first.", mention_author=False)
            return
        if voice.is_playing():
            await ctx.reply("I'm already speaking. Wait for me to finish.", mention_author=False)
            return

        path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as temp:
                path = temp.name
            communicate = edge_tts.Communicate(text[:800], voice="en-US-GuyNeural")
            await communicate.save(path)

            finished = asyncio.Event()

            def after_playback(error: Exception | None) -> None:
                if error:
                    log.error("Discord voice playback error: %s", error)
                bot.loop.call_soon_threadsafe(finished.set)

            voice.play(discord.FFmpegPCMAudio(path), after=after_playback)
            await finished.wait()
        except Exception:
            log.exception("Speech playback failed")
            await ctx.reply(
                "Speech playback failed. Check FFmpeg and voice permissions.",
                mention_author=False,
            )
        finally:
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    log.warning("Could not remove temporary speech file")

    @bot.command(name="clear")
    async def clear(ctx: commands.Context) -> None:
        channel_context.pop(ctx.channel.id, None)
        await ctx.reply("Temporary context cleared for this channel.", mention_author=False)

    @bot.command(name="status")
    async def status(ctx: commands.Context) -> None:
        connected = bool(ctx.voice_client and ctx.voice_client.is_connected())
        await ctx.reply(
            f"Online. Voice connected: **{'yes' if connected else 'no'}**. "
            "Live voice listening: **not implemented**.",
            mention_author=False,
        )

    return bot
