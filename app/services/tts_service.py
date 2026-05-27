import asyncio
import logging
import requests
from typing import Optional
from pydub import AudioSegment
import io
import audioop

logger = logging.getLogger(__name__)


class TTSService:
    def __init__(self, api_key: str = None):
        from ..core.config import settings
        self.api_key = api_key or settings.ELEVENLABS_API_KEY
        # Read voice from settings (populated via .env ELEVENLABS_VOICE_EN)
        self.default_voice = getattr(settings, "ELEVENLABS_VOICE_EN", None)

    def synthesize(self, text: str, voice: Optional[str] = None) -> Optional[bytes]:
        if not self.api_key:
            logger.warning("ElevenLabs API key not set; TTS disabled.")
            return None

        voice_id = voice or self.default_voice
        if not voice_id:
            logger.warning("No ElevenLabs voice specified.")
            return None

        url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
        headers = {"xi-api-key": self.api_key, "Content-Type": "application/json"}
        payload = {"text": text}

        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=30)
            resp.raise_for_status()
            mp3_bytes = resp.content

            audio = AudioSegment.from_file(io.BytesIO(mp3_bytes), format="mp3")
            audio = audio.set_frame_rate(8000).set_channels(1).set_sample_width(2)

            pcm16 = audio.raw_data  

            ulaw_bytes = audioop.lin2ulaw(pcm16, 2)  

            logger.info(f"TTS produced μ-law bytes: {len(ulaw_bytes)}")
            return ulaw_bytes

        except Exception as e:
            logger.exception(f"ElevenLabs TTS error: {e}")
            return None

    async def text_to_speech(self, text: str, voice: Optional[str] = None) -> bytes:
        """Async wrapper around synthesize() for use in async contexts."""
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, lambda: self.synthesize(text, voice))
        return result or b""
