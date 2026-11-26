"""Gemini provider using the official google-genai SDK.

Tool calls are handled manually so AgentDesk can route them through its MCP
manager instead of allowing the model SDK to execute arbitrary Python callables.
"""
from __future__ import annotations

import logging
import os
from typing import Any, AsyncIterator, Dict, List, Optional

from google import genai
from google.genai import types

from .base import BaseLLMProvider
from ..config import settings

logger = logging.getLogger("agentdesk.llm.gemini")

MISSING_KEY_MESSAGE = (
    "Gemini API key is not configured. Add GEMINI_API_KEY in your .env file "
    "or configure it in AgentDesk Settings."
)


class GeminiProvider(BaseLLMProvider):
    """Google Gemini provider with plain-text and manual function-calling APIs."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
    ) -> None:
        self.api_key = (
            api_key
            if api_key is not None
            else (settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY", ""))
        )
        self.model = model or settings.GEMINI_MODEL or "gemini-3.8-flash"
        self._client: Optional[genai.Client] = None
        if self.api_key.strip():
            self._client = genai.Client(api_key=self.api_key)

    def _get_client(self) -> Optional[genai.Client]:
        if not self.api_key.strip() and settings.GEMINI_API_KEY.strip():
            self.api_key = settings.GEMINI_API_KEY
            self._client = genai.Client(api_key=self.api_key)
        return self._client if self.api_key.strip() else None

    @staticmethod
    def _convert_messages(messages: List[Dict[str, str]]) -> List[types.Content]:
        contents = []
        for message in messages:
            role = "user" if message.get("role") == "user" else "model"
            contents.append(
                types.Content(
                    role=role,
                    parts=[types.Part.from_text(text=message.get("content", ""))],
                )
            )
        return contents

    @staticmethod
    def _generation_config(system_instruction: Optional[str] = None):
        if system_instruction:
            return types.GenerateContentConfig(system_instruction=system_instruction)
        return None

    async def generate_text(
        self,
        messages: List[Dict[str, str]],
        system_instruction: Optional[str] = None,
        **kwargs: Any,
    ) -> str:
        client = self._get_client()
        if not client:
            return MISSING_KEY_MESSAGE
        response = await client.aio.models.generate_content(
            model=self.model,
            contents=self._convert_messages(messages),
            config=self._generation_config(system_instruction),
        )
        return response.text or ""

    async def stream_text(
        self,
        messages: List[Dict[str, str]],
        system_instruction: Optional[str] = None,
        **kwargs: Any,
    ) -> AsyncIterator[str]:
        client = self._get_client()
        if not client:
            yield MISSING_KEY_MESSAGE
            return

        response_stream = await client.aio.models.generate_content_stream(
            model=self.model,
            contents=self._convert_messages(messages),
            config=self._generation_config(system_instruction),
        )
        async for chunk in response_stream:
            if chunk.text:
                yield chunk.text

    async def generate_with_tools(
        self,
        messages: List[Dict[str, str]],
        tool_declarations: List[Dict[str, Any]],
        state: Optional[List[types.Content]] = None,
        function_responses: Optional[List[Dict[str, Any]]] = None,
        system_instruction: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Request a model decision and return any function calls without executing them.

        `state` contains the exact model Content objects returned by Gemini. Keeping
        these intact is important for newer Gemini models that attach thought
        signatures to function-call turns.
        """
        client = self._get_client()
        if not client:
            return {
                "text": MISSING_KEY_MESSAGE,
                "function_calls": [],
                "state": state or self._convert_messages(messages),
            }

        contents = list(state) if state is not None else self._convert_messages(messages)

        if function_responses:
            response_parts = []
            for item in function_responses:
                response_parts.append(
                    types.Part.from_function_response(
                        name=item["name"],
                        response=item.get("response") or {},
                    )
                )
            contents.append(types.Content(role="tool", parts=response_parts))

        declarations = [
            types.FunctionDeclaration(
                name=item["name"],
                description=item.get("description", ""),
                parameters_json_schema=item.get("parameters") or {
                    "type": "object",
                    "properties": {},
                },
            )
            for item in tool_declarations
        ]
        tool = types.Tool(function_declarations=declarations)
        config = types.GenerateContentConfig(
            tools=[tool],
            tool_config=types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(mode="AUTO")
            ),
            system_instruction=system_instruction,
        )

        response = await client.aio.models.generate_content(
            model=self.model,
            contents=contents,
            config=config,
        )

        candidate_content = None
        if response.candidates:
            candidate_content = response.candidates[0].content
        if candidate_content is not None:
            # Preserve the original Content object, including any Gemini thought
            # signature metadata. Do not rebuild it from just the function args.
            contents.append(candidate_content)

        function_calls = []
        if candidate_content is not None:
            for part in candidate_content.parts or []:
                function_call = getattr(part, "function_call", None)
                if function_call and function_call.name:
                    args = function_call.args or {}
                    function_calls.append({
                        "name": function_call.name,
                        "args": dict(args),
                    })

        return {
            "text": response.text or "",
            "function_calls": function_calls,
            "state": contents,
        }
