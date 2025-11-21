import logging
import asyncio
import websockets
import json
from typing import Optional, Callable, AsyncGenerator
import base64

logger = logging.getLogger(__name__)

class STTService:
    """Real-time streaming STT using Deepgram's WebSocket API"""
    
    def __init__(self, api_key: str = None):
        from ..core.config import settings
        self.api_key = api_key or settings.DEEPGRAM_API_KEY
        self.websocket_url = "wss://api.deepgram.com/v1/listen"
        
    async def transcribe_stream(self, audio_generator: AsyncGenerator[bytes, None]) -> AsyncGenerator[str, None]:
        """Real-time streaming transcription"""
        
        headers = {
            "Authorization": f"Token {self.api_key}",
        }
        
        params = {
            "model": "nova-2",
            "interim_results": "true",
            "endpointing": "500",  
            "vad_events": "true",  
            "punctuate": "true",
            "numerals": "true",
            "utterance_end_ms": "1000"  
        }
        
        query_string = "&".join([f"{k}={v}" for k, v in params.items()])
        url = f"{self.websocket_url}?{query_string}"
        
        try:
            async with websockets.connect(url, extra_headers=headers) as websocket:
                logger.info("Deepgram WebSocket connected")
                
                async def send_audio():
                    async for audio_chunk in audio_generator:
                        if audio_chunk:
                            await websocket.send(audio_chunk)
                    await websocket.send(json.dumps({"type": "CloseStream"}))
                
                send_task = asyncio.create_task(send_audio())
                
                async for message in websocket:
                    data = json.loads(message)
                    
                    if data.get("type") == "Results":
                        channel = data.get("channel", {})
                        alternatives = channel.get("alternatives", [])
                        
                        if alternatives:
                            transcript = alternatives[0].get("transcript", "").strip()
                            is_final = alternatives[0].get("confidence", 0) > 0.8
                            
                            if transcript and is_final:
                                logger.debug(f"Final transcript: {transcript}")
                                yield transcript
                
                await send_task
                
        except Exception as e:
            logger.error(f"Deepgram WebSocket error: {e}")
            raise

    def transcribe_bytes(self, audio_bytes: bytes, mimetype: str = "audio/wav") -> Optional[str]:
        """Fallback for single audio chunks"""
        import requests
        
        headers = {
            "Authorization": f"Token {self.api_key}",
            "Content-Type": mimetype,
        }
        
        params = {
            "model": "nova-2",
            "punctuate": "true",
            "numerals": "true",
            "endpointing": "500"
        }
        
        try:
            resp = requests.post(
                "https://api.deepgram.com/v1/listen", 
                params=params, 
                headers=headers, 
                data=audio_bytes, 
                timeout=10
            )
            resp.raise_for_status()
            payload = resp.json()
            
            results = payload.get("results", {})
            channels = results.get("channels", [])
            if channels:
                alternatives = channels[0].get("alternatives", [])
                if alternatives:
                    transcript = alternatives[0].get("transcript", "").strip()
                    logger.debug(f"Deepgram transcript: {transcript}")
                    return transcript
            return None
            
        except Exception as e:
            logger.error(f"Deepgram transcription error: {e}")
            return None

def pcm16le_bytes_to_wav_bytes(pcm_bytes: bytes, sample_rate: int = 8000) -> bytes:
    import struct
    import io

    num_channels = 1
    bits_per_sample = 16
    byte_rate = sample_rate * num_channels * bits_per_sample // 8
    block_align = num_channels * bits_per_sample // 8
    data_size = len(pcm_bytes)
    
    wav_header = struct.pack(
        '<4sI4s4sIHHIIHH4sI',
        b'RIFF', 
        36 + data_size,  
        b'WAVE',  
        b'fmt ',  
        16,  
        1,  
        num_channels,  
        sample_rate,  
        byte_rate,  
        block_align,  
        bits_per_sample,  
        b'data', 
        data_size  
    )
    
    return wav_header + pcm_bytes