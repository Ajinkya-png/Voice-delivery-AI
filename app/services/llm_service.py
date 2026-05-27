import asyncio
import json
import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class LLMService:
    """
    Multi-provider LLM service.
    Reads LLM_PROVIDER from settings (anthropic | openai) and routes accordingly.
    Exposes:
      - generate_reply(prompt)             simple single-turn call
      - generate_response(messages, ...)   multi-turn with optional tool calling
    """

    def __init__(self, api_key: Optional[str] = None):
        from ..core.config import settings

        self.provider = settings.LLM_PROVIDER.lower()
        self.model = settings.LLM_MODEL
        self.temperature = float(settings.LLM_TEMPERATURE)
        self.max_tokens = int(settings.LLM_MAX_TOKENS)

        if self.provider == "anthropic":
            import anthropic
            self._client = anthropic.Anthropic(
                api_key=api_key or settings.ANTHROPIC_API_KEY
            )
        else:
            import openai
            self._client = openai.OpenAI(
                api_key=api_key or settings.OPENAI_API_KEY
            )

        logger.info(f"LLMService initialised — provider={self.provider}, model={self.model}")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def generate_reply(self, prompt: str) -> str:
        """Simple single-turn generation. Returns plain text."""
        try:
            messages = [{"role": "user", "content": prompt}]
            result = await self.generate_response(messages=messages)
            return result.get("content") or "Sorry, I could not generate a response."
        except Exception as e:
            logger.exception(f"generate_reply error: {e}")
            return "Sorry — I'm having trouble responding right now."

    async def generate_response(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict]] = None,
        tool_choice: str = "auto",
    ) -> Dict[str, Any]:
        """
        Multi-turn generation with optional tool calling.
        Returns {"content": str, "tool_calls": list, "stop_reason": str}.
        """
        loop = asyncio.get_event_loop()
        try:
            if self.provider == "anthropic":
                return await loop.run_in_executor(
                    None, lambda: self._anthropic_generate(messages, tools)
                )
            else:
                return await loop.run_in_executor(
                    None, lambda: self._openai_generate(messages, tools, tool_choice)
                )
        except Exception as e:
            logger.exception(f"generate_response error: {e}")
            return {
                "content": "Sorry — I'm having trouble responding right now.",
                "tool_calls": [],
                "stop_reason": "error",
            }

    # ------------------------------------------------------------------
    # Provider implementations (sync, called via run_in_executor)
    # ------------------------------------------------------------------

    def _anthropic_generate(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict]] = None,
    ) -> Dict[str, Any]:
        # Separate system prompt from conversation messages
        system_msg = ""
        filtered: List[Dict[str, Any]] = []
        for msg in messages:
            if msg.get("role") == "system":
                system_msg = msg.get("content", "")
            elif msg.get("role") in ("user", "assistant"):
                filtered.append({"role": msg["role"], "content": msg.get("content", "")})

        kwargs: Dict[str, Any] = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "messages": filtered,
        }
        if system_msg:
            kwargs["system"] = system_msg
        if tools:
            kwargs["tools"] = [
                {
                    "name": t.get("name", ""),
                    "description": t.get("description", ""),
                    "input_schema": t.get(
                        "parameters", {"type": "object", "properties": {}}
                    ),
                }
                for t in tools
            ]

        response = self._client.messages.create(**kwargs)

        content_text = ""
        tool_calls: List[Dict] = []
        for block in response.content:
            if block.type == "text":
                content_text = block.text
            elif block.type == "tool_use":
                tool_calls.append(
                    {"id": block.id, "name": block.name, "arguments": block.input}
                )

        return {
            "content": content_text,
            "tool_calls": tool_calls,
            "stop_reason": response.stop_reason,
        }

    def _openai_generate(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict]] = None,
        tool_choice: str = "auto",
    ) -> Dict[str, Any]:
        kwargs: Dict[str, Any] = {
            "model": self.model or "gpt-4o-mini",
            "messages": messages,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
        }
        if tools:
            kwargs["tools"] = [{"type": "function", "function": t} for t in tools]
            kwargs["tool_choice"] = tool_choice

        response = self._client.chat.completions.create(**kwargs)
        choice = response.choices[0]

        content = choice.message.content or ""
        tool_calls: List[Dict] = []
        if choice.message.tool_calls:
            for tc in choice.message.tool_calls:
                try:
                    args = json.loads(tc.function.arguments)
                except (json.JSONDecodeError, TypeError):
                    args = {}
                tool_calls.append(
                    {"id": tc.id, "name": tc.function.name, "arguments": args}
                )

        return {
            "content": content,
            "tool_calls": tool_calls,
            "stop_reason": choice.finish_reason,
        }
