"""Agent orchestration: Gemini tool selection + MCP execution.

The orchestrator owns the agent loop. The LLM provider only translates Gemini
requests/responses; MCPClientManager remains the only component that executes
MCP calls.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any, AsyncIterator, Callable, Dict, List, Optional

from ..llm.gemini_provider import GeminiProvider
from ..mcp.manager import MCPClientManager
from ..mcp.models import MCPTool
from ..execution.manager import ExecutionManager

logger = logging.getLogger("agentdesk.agent")


def _safe_function_name(server_id: str, tool_name: str) -> str:
    """Create a stable, Gemini-compatible name even when servers reuse names."""
    raw = f"{server_id}_{tool_name}"
    safe = re.sub(r"[^a-zA-Z0-9_]", "_", raw)
    if not safe or not safe[0].isalpha():
        safe = f"mcp_{safe}"
    return safe[:60]


def _clean_schema(value: Any) -> Any:
    """Normalize MCP JSON Schema for Gemini without dropping property names.

    JSON Schema uses arbitrary keys inside ``properties`` (for example,
    ``expression``). Those keys are schema field names, not schema keywords,
    so they must be preserved rather than filtered against the keyword allowlist.
    """
    allowed = {
        "type", "description", "properties", "required", "items", "enum",
        "format", "nullable", "minimum", "maximum", "minLength",
        "maxLength", "minItems", "maxItems", "default", "title",
    }
    if isinstance(value, list):
        return [_clean_schema(item) for item in value]
    if not isinstance(value, dict):
        return value

    cleaned: Dict[str, Any] = {}
    for key, item in value.items():
        if key == "properties" and isinstance(item, dict):
            # Preserve every declared argument name and clean its schema.
            cleaned["properties"] = {
                str(property_name): _clean_schema(property_schema)
                for property_name, property_schema in item.items()
            }
        elif key in allowed:
            cleaned[key] = _clean_schema(item)

    # Gemini rejects required names that are not declared in properties.
    properties = cleaned.get("properties", {})
    if "required" in cleaned:
        required = cleaned["required"]
        if isinstance(required, list):
            cleaned["required"] = [
                name for name in required if name in properties
            ]
            if not cleaned["required"]:
                cleaned.pop("required")
        else:
            cleaned.pop("required")

    return cleaned


def _json_safe(value: Any, limit: int = 20000) -> Any:
    """Convert MCP results to bounded JSON-safe values for Gemini and the UI."""
    try:
        encoded = json.dumps(value, ensure_ascii=False, default=str)
        if len(encoded) > limit:
            return {"truncated": True, "preview": encoded[:limit]}
        return json.loads(encoded)
    except (TypeError, ValueError):
        return str(value)[:limit]


class AgentOrchestrator:
    """Run one user turn, including zero or more MCP tool calls."""

    def __init__(
        self,
        provider: Optional[GeminiProvider] = None,
        manager: Optional[MCPClientManager] = None,
        max_tool_rounds: int = 5,
        execution_manager: Optional[ExecutionManager] = None,
        conversation_id: str = "",
        approval_notify=None,
        approval_scope: str = "default",
        tool_filter: Optional[Callable[[MCPTool], bool]] = None,
    ) -> None:
        self.provider = provider or GeminiProvider()
        if manager is None:
            from ..mcp.manager import mcp_manager
            manager = mcp_manager
        self.manager = manager
        self.max_tool_rounds = max(1, max_tool_rounds)
        self.execution = execution_manager or ExecutionManager(self.manager)
        self.conversation_id = conversation_id
        self.approval_notify = approval_notify
        self.approval_scope = approval_scope
        self.tool_filter = tool_filter

    def _tool_definitions(self, tools: List[MCPTool]):
        declarations = []
        registry = {}
        for tool in tools:
            function_name = _safe_function_name(tool.server_id, tool.name)
            # Avoid the unlikely case where sanitization causes a collision.
            base_name = function_name
            suffix = 2
            while function_name in registry:
                function_name = f"{base_name[:54]}_{suffix}"
                suffix += 1
            registry[function_name] = tool

            schema = _clean_schema(tool.input_schema or {})
            if not isinstance(schema, dict) or schema.get("type") != "object":
                schema = {"type": "object", "properties": {}}
            declarations.append({
                "name": function_name,
                "description": (
                    f"MCP server: {tool.server_name}. "
                    f"Tool: {tool.name}. {tool.description}"
                )[:1000],
                "parameters": schema,
            })
        return declarations, registry

    async def stream_turn(
        self,
        messages: List[Dict[str, str]],
        system_instruction: Optional[str] = None,
    ) -> AsyncIterator[Dict[str, Any]]:
        """Yield UI events; every agent tool call passes through approval and audit."""
        all_tools = self.manager.get_all_tools()
        tools = [t for t in all_tools if self.tool_filter(t)] if self.tool_filter else all_tools
        if not tools:
            latest = str(messages[-1].get("content", "")) if messages else ""
            tool_intent = re.search(
                r"\b(calculate|compute|run|execute|call the tool|use the tool|fetch|query the database)\b",
                latest,
                re.IGNORECASE,
            )
            if tool_intent and not all_tools:
                yield {
                    "type": "token",
                    "content": (
                        "I can't execute that request because no MCP servers are currently connected. "
                        "Connect a server that provides the required tool, then try again."
                    ),
                }
                return
            try:
                async with asyncio.timeout(60):
                    async for token in self.provider.stream_text(
                        messages, system_instruction=system_instruction
                    ):
                        if token:
                            yield {"type": "token", "content": token}
            except TimeoutError:
                yield {"type": "token", "content": "The model request timed out after 60 seconds. Please retry."}
            return

        declarations, registry = self._tool_definitions(tools)
        state = None
        function_responses = None

        for round_number in range(self.max_tool_rounds):
            decision = await self.provider.generate_with_tools(
                messages=messages,
                tool_declarations=declarations,
                state=state,
                function_responses=function_responses,
                system_instruction=system_instruction,
            )
            state = decision["state"]
            calls = decision.get("function_calls") or []

            if not calls:
                answer = decision.get("text") or "I couldn't generate a response."
                # Preserve the existing chunk event contract. The provider's
                # function-call decision is unary; final text is sent as one chunk.
                if answer:
                    yield {"type": "token", "content": answer}
                return

            function_responses = []
            for call in calls:
                function_name = call.get("name")
                tool = registry.get(function_name)
                if tool is None:
                    result_payload = {
                        "ok": False,
                        "error": f"Unknown tool requested by model: {function_name}",
                    }
                    function_responses.append({
                        "name": function_name,
                        "response": result_payload,
                    })
                    yield {
                        "type": "tool_result",
                        "tool_name": function_name,
                        "success": False,
                        "content": result_payload["error"],
                    }
                    continue

                arguments = call.get("args") or {}
                if not isinstance(arguments, dict):
                    arguments = {}

                yield {
                    "type": "tool_start",
                    "tool_name": tool.name,
                    "server_id": tool.server_id,
                    "server_name": tool.server_name,
                    "arguments": arguments,
                }
                try:
                    if not self.manager.is_connected(tool.server_id):
                        unavailable_message = (
                            f"The selected MCP server '{tool.server_name}' is no longer connected. "
                            "No alternate server was selected automatically."
                        )
                        result_payload = await self.execution.record_unavailable(
                            conversation_id=self.conversation_id,
                            tool=tool,
                            arguments=arguments,
                            error=unavailable_message,
                        )
                    elif self.approval_notify is None:
                        raise RuntimeError("Approval channel is unavailable; refusing to execute tool.")
                    else:
                        # Bounded recovery: retry only transient infrastructure failures.
                        # Rejections, timeouts, validation errors and permission failures are not replayed.
                        result_payload = None
                        for attempt in range(2):
                            result_payload = await self.execution.execute_agent_tool(
                                conversation_id=self.conversation_id,
                                tool=tool,
                                arguments=arguments,
                                notify=self.approval_notify,
                                approval_scope=self.approval_scope,
                            )
                            if (
                                result_payload.get("ok")
                                or result_payload.get("rejected")
                                or result_payload.get("cancelled")
                                or result_payload.get("expired")
                            ):
                                break
                            failure_text = str(result_payload.get("error", "")).lower()
                            transient = any(marker in failure_text for marker in (
                                "connection", "temporarily unavailable", "service unavailable",
                                "transport closed", "broken pipe", "network",
                            ))
                            if not transient or attempt == 1:
                                result_payload["failure_class"] = "transient" if transient else "execution"
                                result_payload["retryable"] = transient and attempt == 0
                                break
                            logger.warning("Transient MCP failure for %s; retrying once", tool.name)
                        if result_payload is None:
                            result_payload = {"ok": False, "error": "Execution did not return a result."}
                except Exception as exc:
                    logger.exception("Controlled MCP tool execution failed: %s", tool.name)
                    result_payload = {
                        "ok": False,
                        "tool_name": tool.name,
                        "server_name": tool.server_name,
                        "error": str(exc)[:2000],
                    }

                function_responses.append({
                    "name": function_name,
                    "response": _json_safe(result_payload),
                })
                yield {
                    "type": "tool_result",
                    "tool_name": tool.name,
                    "server_id": tool.server_id,
                    "server_name": tool.server_name,
                    "success": result_payload.get("ok", False),
                    "execution_id": result_payload.get("execution_id"),
                    "content": result_payload.get("text")
                    or result_payload.get("error")
                    or json.dumps(result_payload.get("result"), ensure_ascii=False),
                }

        # The model repeatedly requested tools and did not finish within the cap.
        yield {
            "type": "token",
            "content": (
                "I reached the maximum number of tool-execution rounds for this "
                "request. Please narrow the task or try again."
            ),
        }
