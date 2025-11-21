import base64
import io
import wave
import audioop
import logging
import asyncio
from typing import Dict, Any, Optional

from ..services.stt_service import STTService
from ..services.tts_service import TTSService
from ..services.llm_service import LLMService
from .state_manager import StateManager
from ..core.config import settings

logger = logging.getLogger(__name__)

_AUDIO_STORE: Dict[str, bytes] = {}


def ulaw_to_wav_bytes(ulaw_bytes: bytes, channels=1, sample_rate=8000) -> bytes:
    """
    Convert μ-law PCM bytes (8-bit) to 16-bit PCM WAV bytes.
    """
    try:
        pcm16 = audioop.ulaw2lin(ulaw_bytes, 2)  
        buf = io.BytesIO()
        wf = wave.open(buf, "wb")
        wf.setnchannels(channels)
        wf.setsampwidth(2)  # 16-bit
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
        try:
            pcm_bytes = base64.b64decode(media_payload_b64)

            logger.info(f"[process_audio] Received PCM bytes: {len(pcm_bytes)}")

            from .utils_audio import pcm16le_bytes_to_wav_bytes 
            wav_bytes = pcm16le_bytes_to_wav_bytes(pcm_bytes, sample_rate=8000)

            loop = __import__("asyncio").get_running_loop()
            transcript = await loop.run_in_executor(None, self.stt.transcribe_bytes, wav_bytes, "audio/wav")
            logger.info(f"[process_audio] Transcript: {transcript}")

            if not transcript:
                logger.info("[process_audio] No transcript returned, skipping reply.")
                return None
            reply_text = self.decide_reply(transcript)  
            if not reply_text:
                logger.info("[process_audio] NLU returned no reply.")
                return None

            reply_audio_bytes = await loop.run_in_executor(None, self.tts.synthesize, reply_text)
            if not reply_audio_bytes:
                logger.error("[process_audio] TTS returned None.")
                return None
            return reply_audio_bytes

        except Exception as e:
            logger.exception(f"[process_audio] Unexpected error: {e}")
            return None
        
    async def process_text(self, text: str) -> bytes:
        """Convert text to audio for initial greetings"""
        try:
            from ..services.tts_service import TTSService
            tts_service = TTSService()
            return await tts_service.text_to_speech(text)
        except Exception as e:
            logger.error(f"TTS error: {e}")
            return b""