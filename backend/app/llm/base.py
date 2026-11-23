from abc import ABC, abstractmethod
from typing import AsyncIterator, List, Dict, Any, Optional

class BaseLLMProvider(ABC):
    """Abstract base class for all LLM providers (Gemini, OpenAI, Anthropic, etc.)."""

    @abstractmethod
    async def generate_text(
        self,
        messages: List[Dict[str, str]],
        system_instruction: Optional[str] = None,
        **kwargs: Any
    ) -> str:
        """Generate complete text response."""
        pass

    @abstractmethod
    def stream_text(
        self,
        messages: List[Dict[str, str]],
        system_instruction: Optional[str] = None,
        **kwargs: Any
    ) -> AsyncIterator[str]:
        """Stream response tokens chunk by chunk."""
        pass
