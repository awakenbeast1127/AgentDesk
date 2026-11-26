import pytest
from backend.app.llm.gemini_provider import GeminiProvider

@pytest.mark.asyncio
async def test_gemini_provider_message_conversion():
    provider = GeminiProvider(api_key="mock_key", model="gemini-3.8-flash")
    messages = [
        {"role": "user", "content": "What is MCP?"},
        {"role": "assistant", "content": "MCP stands for Model Context Protocol."}
    ]
    contents = provider._convert_messages(messages)
    assert len(contents) == 2
    assert contents[0].role == "user"
    assert contents[0].parts[0].text == "What is MCP?"
    assert contents[1].role == "model"
    assert contents[1].parts[0].text == "MCP stands for Model Context Protocol."

@pytest.mark.asyncio
async def test_gemini_provider_missing_key_fallback():
    # When no key is provided, provider should gracefully report missing key rather than crashing
    provider = GeminiProvider(api_key="", model="gemini-3.8-flash")
    provider._client = None
    res = await provider.generate_text([{"role": "user", "content": "Hello"}])
    assert "Gemini API key is not configured" in res

    streamed = []
    async for chunk in provider.stream_text([{"role": "user", "content": "Hello"}]):
        streamed.append(chunk)
    full_text = "".join(streamed)
    assert "Gemini API key is not configured" in full_text
