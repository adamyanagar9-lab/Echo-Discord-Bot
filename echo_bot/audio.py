"""Per-speaker voice activity segmenter for discord-ext-voice-recv."""
from array import array
import asyncio
import io
import math
import wave
from discord.ext import voice_recv

class SpeakerAudioSink(voice_recv.AudioSink):
    SAMPLE_RATE = 48000
    CHANNELS = 2
    SAMPLE_WIDTH = 2
    SILENCE_FRAMES = 28
    MIN_SPEECH_FRAMES = 18
    MAX_FRAMES = 550

    def __init__(self, loop, on_segment, is_consented, on_voice_start):
        super().__init__()
        self.loop = loop
        self.on_segment = on_segment
        self.is_consented = is_consented
        self.on_voice_start = on_voice_start
        self.frames = {}
        self.silence = {}
        self.started = set()

    def wants_opus(self):
        return False

    def write(self, user, data):
        if user is None or getattr(user, "bot", False) or not self.is_consented(user.id):
            return
        pcm = getattr(data, "pcm", None)
        if pcm:
            self.loop.call_soon_threadsafe(self._feed, user.id, bytes(pcm))

    def _feed(self, user_id, pcm):
        if not self.is_consented(user_id):
            self._discard(user_id)
            return
        samples = array("h")
        samples.frombytes(pcm[:len(pcm) - len(pcm) % 2])
        if not samples:
            return
        rms = math.sqrt(sum(x*x for x in samples) / len(samples))
        voiced = rms >= 420
        if voiced and user_id not in self.started:
            self.started.add(user_id)
            self.on_voice_start()
        if voiced or user_id in self.frames:
            self.frames.setdefault(user_id, []).append(pcm)
        if voiced:
            self.silence[user_id] = 0
        elif user_id in self.frames:
            self.silence[user_id] = self.silence.get(user_id, 0) + 1
        count = len(self.frames.get(user_id, []))
        if count >= self.MAX_FRAMES or (count >= self.MIN_SPEECH_FRAMES and self.silence.get(user_id, 0) >= self.SILENCE_FRAMES):
            self._flush(user_id)

    def _discard(self, user_id):
        self.frames.pop(user_id, None)
        self.silence.pop(user_id, None)
        self.started.discard(user_id)

    def _flush(self, user_id):
        frames = self.frames.pop(user_id, [])
        self.silence.pop(user_id, None)
        self.started.discard(user_id)
        if len(frames) < self.MIN_SPEECH_FRAMES or not self.is_consented(user_id):
            return
        output = io.BytesIO()
        with wave.open(output, "wb") as wav:
            wav.setnchannels(self.CHANNELS)
            wav.setsampwidth(self.SAMPLE_WIDTH)
            wav.setframerate(self.SAMPLE_RATE)
            wav.writeframes(b"".join(frames))
        asyncio.create_task(self.on_segment(user_id, output.getvalue()))

    def cleanup(self):
        self.frames.clear()
        self.silence.clear()
        self.started.clear()
