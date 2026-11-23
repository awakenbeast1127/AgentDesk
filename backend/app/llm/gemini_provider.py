import os
import logging
from typing import AsyncIterator, List, Dict, Any, Optional
from google import genai
from google.genai import types
from .base import BaseLLMProvider
from ..config import settings

logger = logging.getLogger("agentdesk.llm.gemini")

class GeminiProvider(BaseLLMProvider):
    """
    Google Gemini LLM provider implemented using the official google-genai SDK.
    Defaults to gemini-3.8-flash for optimal balance of speed, reasoning, and tool execution.
    """

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        if api_key is not None:
            self.api_key = api_key
        else:
            self.api_key = settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY", "")
        self.model = model or settings.GEMINI_MODEL or "gemini-3.8-flash"
        self._client: Optional[genai.Client] = None
        if self.api_key.strip():
            self._client = genai.Client(api_key=self.api_key)

    def _get_client(self) -> Optional[genai.Client]:
        if not self.api_key.strip():
            # Check if settings was updated at runtime
            if settings.GEMINI_API_KEY.strip():
                self.api_key = settings.GEMINI_API_KEY
                self._client = genai.Client(api_key=self.api_key)
        return self._client if self.api_key.strip() else None

    def _convert_messages(self, messages: List[Dict[str, str]]) -> List[types.Content]:
        contents = []
        for msg in messages:
            role = "user" if msg["role"] == "user" else "model"
            contents.append(
                types.Content(
                    role=role,
                    parts=[types.Part.from_text(text=msg["content"])]
                )
            )
        return contents

    async def generate_text(
        self,
        messages: List[Dict[str, str]],
        system_instruction: Optional[str] = None,
        **kwargs: Any
    ) -> str:
        client = self._get_client()
        if not client:
            return (
                "⚠️ **Gemini API Key Missing**\n\n"
                "Please configure your `GEMINI_API_KEY` in `.env` or in the Settings page to enable live responses."
            )

        config = types.GenerateContentConfig(
            system_instruction=system_instruction
        ) if system_instruction else None

        contents = self._convert_messages(messages)
        response = await client.aio.models.generate_content(
            model=self.model,
            contents=contents,
            config=config
        )
        return response.text or ""

    async def stream_text(
        self,
        messages: List[Dict[str, str]],
        system_instruction: Optional[str] = None,
        **kwargs: Any
    ) -> AsyncIterator[str]:
        client = self._get_client()
        if not client:
            warning = (
                "⚠️ **Gemini API Key Missing**\n\n"
                "Please configure your `GEMINI_API_KEY` in `.env` or in the Settings page to enable live responses."
            )
            for word in warning.split(" "):
                yield word + " "
            return

        config = types.GenerateContentConfig(
            system_instruction=system_instruction
        ) if system_instruction else None

        contents = self._convert_messages(messages)
        response_stream = await client.aio.models.generate_content_stream(
            model=self.model,
            contents=contents,
            config=config
        )
        async for chunk in response_stream:
            if chunk.text:
                yield chunk.text
