import asyncio
import base64
import io
import wave
import audioop
import logging
from typing import Dict, Any, Optional

from ..services.stt_service import STTService, pcm16le_bytes_to_wav_bytes
from ..services.tts_service import TTSService
from ..services.llm_service import LLMService
from .state_manager import StateManager
from ..core.config import settings

logger = logging.getLogger(__name__)

_AUDIO_STORE: Dict[str, bytes] = {}


def ulaw_to_wav_bytes(ulaw_bytes: bytes, channels: int = 1, sample_rate: int = 8000) -> bytes:
    """Convert μ-law PCM bytes (8-bit) to 16-bit PCM WAV bytes."""
    try:
        pcm16 = audioop.ulaw2lin(ulaw_bytes, 2)
        buf = io.BytesIO()
        wf = wave.open(buf, "wb")
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16)
        wf.close()
        return buf.getvalue()
    except Exception as e:
        logger.exception("Error converting ulaw->wav: %s", e)
        return b""


class Orchestrator:
    def __init__(self, session_id: str, session_data: Dict[str, Any]):
        self.session_id = session_id
        self.session_data = session_data or {}
        self.stt = STTService()
        self.tts = TTSService()
        self.llm = LLMService()

    async def process_audio(self, media_payload_b64: str) -> Optional[bytes]:
        """Decode base64 audio, transcribe, generate reply, synthesise TTS."""
        try:
            pcm_bytes = base64.b64decode(media_payload_b64)
            logger.info(f"[process_audio] Received PCM bytes: {len(pcm_bytes)}")

            # pcm16le_bytes_to_wav_bytes is imported from stt_service at module top
            wav_bytes = pcm16le_bytes_to_wav_bytes(pcm_bytes, sample_rate=8000)

            loop = asyncio.get_running_loop()
            transcript = await loop.run_in_executor(
                None, self.stt.transcribe_bytes, wav_bytes, "audio/wav"
            )
            logger.info(f"[process_audio] Transcript: {transcript}")

            if not transcript:
                logger.info("[process_audio] No transcript returned, skipping reply.")
                return None

            reply_text = await self.decide_reply(transcript)
            if not reply_text:
                logger.info("[process_audio] LLM returned no reply.")
                return None

            reply_audio_bytes = await loop.run_in_executor(
                None, self.tts.synthesize, reply_text
            )
            if not reply_audio_bytes:
                logger.error("[process_audio] TTS returned None.")
                return None

            return reply_audio_bytes

        except Exception as e:
            logger.exception(f"[process_audio] Unexpected error: {e}")
            return None

    async def decide_reply(self, transcript: str) -> str:
        """Use the LLM to produce a reply given the transcript and current session state."""
        try:
            agent = self.session_data.get("current_agent", "customer_order_agent")
            items = self.session_data.get("order_items", [])
            context = (
                f"You are a food-delivery voice assistant. "
                f"Current agent stage: {agent}. "
                f"Items in cart: {items}. "
                f"Customer said: {transcript}"
            )
            return await self.llm.generate_reply(context)
        except Exception as e:
            logger.error(f"decide_reply error: {e}")
            return "I'm sorry, I didn't understand that. Could you please repeat?"

    async def process_text(self, text: str) -> bytes:
        """Convert text to audio for initial greetings and static responses."""
        try:
            loop = asyncio.get_running_loop()
            result = await loop.run_in_executor(None, self.tts.synthesize, text)
            return result or b""
        except Exception as e:
            logger.error(f"TTS error in process_text: {e}")
            return b""
