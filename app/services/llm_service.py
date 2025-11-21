import logging
import openai
from typing import Optional

logger = logging.getLogger(__name__)

class LLMService:
    def __init__(self, api_key: Optional[str] = None):
        from ..core.config import settings
        self.api_key = api_key or settings.OPENAI_API_KEY
        openai.api_key = self.api_key
        self.model = "gpt-4o-mini" if self.api_key else "gpt-3.5-turbo"

    async def generate_reply(self, prompt: str) -> str:
        try:
            resp = openai.ChatCompletion.create(
                model=self.model,
                messages=[{"role":"system","content":"You are a helpful food-delivery voice assistant."},
                          {"role":"user","content": prompt}],
                max_tokens=200,
                temperature=0.2,
            )
            text = resp["choices"][0]["message"]["content"].strip()
            logger.debug(f"LLM reply: {text[:120]}")
            return text
        except Exception as e:
            logger.exception(f"LLM generation error: {e}")
            return "Sorry — I'm having trouble responding right now."
