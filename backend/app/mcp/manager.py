import os
import sys
import logging
import asyncio
from contextlib import AsyncExitStack
from typing import Dict, List, Optional, Any
from urllib.parse import urlparse

from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters
from mcp.client.streamable_http import streamable_http_client
from .models import MCPTool, ServerStatusEnum, TransportTypeEnum

logger = logging.getLogger("agentdesk.mcp.manager")

# Blocked dangerous shell metacharacters in commands when passed directly
DANGEROUS_COMMAND_CHARS = [";", "&&", "||", "|", "`", "$", ">", "<"]

class MCPClientManager:
    """
    Modular manager maintaining independent MCP client sessions.
    Decoupled from LLM providers and Agent Engine.
    Supports local stdio and remote Streamable HTTP transports.
    """

    def __init__(self):
        self._active_sessions: Dict[str, ClientSession] = {}
        self._exit_stacks: Dict[str, AsyncExitStack] = {}
        self._server_statuses: Dict[str, Dict[str, Any]] = {}
        self._tool_catalog: Dict[str, List[MCPTool]] = {}
        self._server_names_to_ids: Dict[str, str] = {}
        self._lock: Optional[asyncio.Lock] = None

    def _get_lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    def get_server_status(self, server_id: str) -> Dict[str, Any]:
        return self._server_statuses.get(server_id, {
            "status": ServerStatusEnum.DISCONNECTED,
            "error_message": None,
            "tool_count": 0
        })

    def is_connected(self, server_id: str) -> bool:
        return server_id in self._active_sessions

    def _validate_command(self, command: str) -> None:
        if not command or not command.strip():
            raise ValueError("Command cannot be empty")
        for char in DANGEROUS_COMMAND_CHARS:
            if char in command:
                raise ValueError(f"Command contains disallowed shell character: '{char}'")

    def _validate_url(self, url: str) -> None:
        if not url or not url.strip():
            raise ValueError("URL cannot be empty")
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            raise ValueError(f"URL must have http or https scheme, got: '{parsed.scheme}'")

    async def connect_server(
        self,
        server_id: str,
        server_name: str,
        transport_type: TransportTypeEnum | str,
        command: Optional[str] = None,
        args: Optional[List[str]] = None,
        url: Optional[str] = None,
        env: Optional[Dict[str, str]] = None,
        headers: Optional[Dict[str, str]] = None,
        is_sensitive: bool = False
    ) -> List[MCPTool]:
        """
        Establish connection to an MCP server, discover its tools, and register it.
        """
        async with self._get_lock():
            # If already connected, disconnect first
            if server_id in self._active_sessions:
                await self._disconnect_unsafe(server_id)

            self._server_statuses[server_id] = {
                "status": ServerStatusEnum.CONNECTING,
                "error_message": None,
                "tool_count": 0
            }
            self._server_names_to_ids[server_name] = server_id

            exit_stack = AsyncExitStack()
            transport_type_str = (
                transport_type.value
                if isinstance(transport_type, TransportTypeEnum)
                else str(transport_type).lower()
            )

            try:
                if transport_type_str == TransportTypeEnum.STDIO.value or transport_type_str == "stdio":
                    if not command or not command.strip():
                        raise ValueError("Command cannot be empty")
                    self._validate_command(command)

                    # Build environment safely without leaking secrets
                    safe_env = dict(os.environ)
                    if env:
                        safe_env.update(env)

                    params = StdioServerParameters(
                        command=command,
                        args=args or [],
                        env=safe_env
                    )
                    logger.info(f"Connecting to stdio MCP server '{server_name}' [id={server_id}] with command={command}")
                    read_stream, write_stream = await exit_stack.enter_async_context(stdio_client(params))

                elif transport_type_str == TransportTypeEnum.STREAMABLE_HTTP.value or transport_type_str == "streamable_http":
                    if not url or not url.strip():
                        raise ValueError("URL cannot be empty")
                    self._validate_url(url)

                    logger.info(f"Connecting to Streamable HTTP MCP server '{server_name}' [id={server_id}] at {url}")
                    read_stream, write_stream = await exit_stack.enter_async_context(
                        streamable_http_client(url)
                    )

                else:
                    raise ValueError(f"Unsupported transport type: {transport_type}")

                # Enter ClientSession
                session = await exit_stack.enter_async_context(ClientSession(read_stream, write_stream))
                
                # Initialize session with MCP server
                await asyncio.wait_for(session.initialize(), timeout=15.0)

                # Discover available tools
                tools_result = await asyncio.wait_for(session.list_tools(), timeout=10.0)
                discovered_tools: List[MCPTool] = []

                raw_tools = getattr(tools_result, "tools", [])
                for t in raw_tools:
                    tool_item = MCPTool(
                        name=t.name,
                        description=t.description or "",
                        input_schema=t.input_schema if isinstance(t.input_schema, dict) else {},
                        server_name=server_name,
                        server_id=server_id,
                        is_sensitive=is_sensitive
                    )
                    discovered_tools.append(tool_item)

                # Store active references
                self._exit_stacks[server_id] = exit_stack
                self._active_sessions[server_id] = session
                self._tool_catalog[server_id] = discovered_tools
                self._server_statuses[server_id] = {
                    "status": ServerStatusEnum.CONNECTED,
                    "error_message": None,
                    "tool_count": len(discovered_tools)
                }

                logger.info(f"Successfully connected server '{server_name}' with {len(discovered_tools)} tools discovered.")
                return discovered_tools

            except Exception as e:
                logger.error(f"Failed to connect to MCP server '{server_name}': {e}", exc_info=True)
                await exit_stack.aclose()
                self._server_statuses[server_id] = {
                    "status": ServerStatusEnum.ERROR,
                    "error_message": str(e),
                    "tool_count": 0
                }
                raise

    async def disconnect_server(self, server_id: str) -> None:
        """Disconnect an active MCP server session and update catalog."""
        async with self._get_lock():
            await self._disconnect_unsafe(server_id)

    async def _disconnect_unsafe(self, server_id: str) -> None:
        if server_id in self._exit_stacks:
            stack = self._exit_stacks.pop(server_id)
            try:
                await stack.aclose()
            except Exception as e:
                logger.warning(f"Error during disconnect of server {server_id}: {e}")

        self._active_sessions.pop(server_id, None)
        self._tool_catalog.pop(server_id, None)
        
        current_status = self._server_statuses.get(server_id, {})
        self._server_statuses[server_id] = {
            "status": ServerStatusEnum.DISCONNECTED,
            "error_message": current_status.get("error_message"),
            "tool_count": 0
        }
        logger.info(f"Server {server_id} disconnected.")

    def get_server_tools(self, server_id: str) -> List[MCPTool]:
        return self._tool_catalog.get(server_id, [])

    def get_all_tools(self, search: Optional[str] = None) -> List[MCPTool]:
        """
        Aggregate tools from all connected servers.
        Optionally filter by name or description.
        """
        all_tools: List[MCPTool] = []
        for server_tools in self._tool_catalog.values():
            all_tools.extend(server_tools)

        if search and search.strip():
            q = search.lower().strip()
            all_tools = [
                t for t in all_tools
                if q in t.name.lower() or q in t.description.lower() or q in t.server_name.lower()
            ]

        return all_tools

    async def call_tool(
        self,
        server_id_or_name: str,
        tool_name: str,
        arguments: Optional[Dict[str, Any]] = None,
        timeout: float = 30.0
    ) -> Dict[str, Any]:
        """
        Execute a tool on the specified connected MCP server.
        """
        server_id = server_id_or_name
        if server_id not in self._active_sessions:
            server_id = self._server_names_to_ids.get(server_id_or_name, server_id_or_name)

        session = self._active_sessions.get(server_id)
        if not session:
            raise RuntimeError(f"Server '{server_id_or_name}' is not connected")

        logger.info(f"Calling tool '{tool_name}' on server '{server_id}' with args={arguments}")
        try:
            result = await asyncio.wait_for(
                session.call_tool(tool_name, arguments or {}),
                timeout=timeout
            )

            # Format CallToolResult into JSON-serializable dictionary
            content_list = []
            if hasattr(result, "content") and result.content:
                for item in result.content:
                    if hasattr(item, "text"):
                        content_list.append({"type": "text", "text": item.text})
                    elif hasattr(item, "data"):
                        content_list.append({"type": "data", "data": str(item.data)})

            is_error = getattr(result, "is_error", False)
            structured = getattr(result, "structured_content", None)

            return {
                "tool_name": tool_name,
                "server_id": server_id,
                "is_error": is_error,
                "content": content_list,
                "structured_content": structured,
                "text": content_list[0]["text"] if content_list and content_list[0].get("type") == "text" else str(result)
            }
        except asyncio.TimeoutError:
            logger.error(f"Tool call '{tool_name}' on server '{server_id}' timed out after {timeout}s")
            raise TimeoutError(f"Tool execution timed out after {timeout} seconds")
        except Exception as e:
            logger.error(f"Error executing tool '{tool_name}' on server '{server_id}': {e}", exc_info=True)
            raise

    async def cleanup_all(self) -> None:
        """Disconnect and clean up all active MCP servers."""
        server_ids = list(self._active_sessions.keys())
        for sid in server_ids:
            try:
                await self.disconnect_server(sid)
            except Exception as e:
                logger.warning(f"Error cleaning up server {sid}: {e}")
        logger.info("All MCP sessions cleaned up.")

# Global singleton instance
mcp_manager = MCPClientManager()
