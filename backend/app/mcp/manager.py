"""MCP client connection manager for AgentDesk.

Each connected MCP server is owned by one asyncio task. That task creates,
uses, and closes its MCP transport/session, avoiding AnyIO cancel-scope
errors caused by entering and exiting an MCP context manager in different
tasks.
"""

import asyncio
import logging
import os
from contextlib import AsyncExitStack
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.client.streamable_http import streamable_http_client

from .models import MCPTool, ServerStatusEnum, TransportTypeEnum


logger = logging.getLogger("agentdesk.mcp.manager")

# These characters are rejected in the executable command. Arguments are
# passed as an argument list and no shell is used.
DANGEROUS_COMMAND_CHARS = [";", "&&", "||", "|", "`", "$", ">", "<"]


class MCPClientManager:
    """Manage independent MCP client connections and their discovered tools."""

    def __init__(self) -> None:
        self._owner_tasks: Dict[str, asyncio.Task] = {}
        self._request_queues: Dict[str, asyncio.Queue] = {}
        self._server_statuses: Dict[str, Dict[str, Any]] = {}
        self._tool_catalog: Dict[str, List[MCPTool]] = {}
        self._server_names_to_ids: Dict[str, str] = {}
        self._lock: Optional[asyncio.Lock] = None

    def _get_lock(self) -> asyncio.Lock:
        """Create the manager lock lazily on the active event loop."""
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    @staticmethod
    def _normalise_transport(transport_type: TransportTypeEnum | str) -> str:
        if isinstance(transport_type, TransportTypeEnum):
            return transport_type.value
        return str(transport_type).strip().lower()

    def _validate_command(self, command: str) -> None:
        if not command or not command.strip():
            raise ValueError("Command cannot be empty")

        for char in DANGEROUS_COMMAND_CHARS:
            if char in command:
                raise ValueError(
                    f"Command contains disallowed shell character: '{char}'"
                )

    def _validate_url(self, url: str) -> None:
        if not url or not url.strip():
            raise ValueError("URL cannot be empty")

        parsed = urlparse(url.strip())
        if parsed.scheme not in ("http", "https"):
            raise ValueError(
                f"URL must have http or https scheme, got: '{parsed.scheme}'"
            )
        if not parsed.hostname:
            raise ValueError("URL must include a valid hostname")
        if parsed.username or parsed.password:
            raise ValueError("Credentials must not be embedded in the URL")

    @staticmethod
    def _stdio_environment(configured_env: Optional[Dict[str, str]]) -> Dict[str, str]:
        """Build a limited child-process environment.

        Keep the OS variables needed to launch programs on Windows, but do
        not blindly expose every backend environment variable or API secret.
        Explicit server environment values are then added.
        """
        allowed_names = {
            "PATH",
            "SYSTEMROOT",
            "WINDIR",
            "TEMP",
            "TMP",
            "COMSPEC",
            "PATHEXT",
            "HOME",
            "LANG",
            "LC_ALL",
        }
        safe_env = {
            key: value
            for key, value in os.environ.items()
            if key.upper() in allowed_names
        }

        for key, value in (configured_env or {}).items():
            if not isinstance(key, str) or not isinstance(value, str):
                raise ValueError("STDIO environment keys and values must be strings")
            safe_env[key] = value

        return safe_env

    @staticmethod
    def _set_future_result(future: asyncio.Future, result: Any) -> None:
        if not future.done():
            future.set_result(result)

    @staticmethod
    def _set_future_exception(future: asyncio.Future, exc: BaseException) -> None:
        if not future.done():
            future.set_exception(exc)

    async def _server_owner(
        self,
        server_id: str,
        server_name: str,
        transport_type: str,
        command: Optional[str],
        args: Optional[List[str]],
        url: Optional[str],
        env: Optional[Dict[str, str]],
        headers: Optional[Dict[str, str]],
        is_sensitive: bool,
        request_queue: asyncio.Queue,
        startup_future: asyncio.Future,
    ) -> None:
        """Own one server's transport/session for its entire lifetime."""
        exit_stack = AsyncExitStack()
        owner_failed = False
        active_request: Optional[Dict[str, Any]] = None

        try:
            if transport_type == TransportTypeEnum.STDIO.value:
                if not command or not command.strip():
                    raise ValueError("Command cannot be empty")
                self._validate_command(command)

                params = StdioServerParameters(
                    command=command,
                    args=args or [],
                    env=self._stdio_environment(env),
                )
                read_stream, write_stream = await exit_stack.enter_async_context(
                    stdio_client(params)
                )

            elif transport_type == TransportTypeEnum.STREAMABLE_HTTP.value:
                if not url or not url.strip():
                    raise ValueError("URL cannot be empty")
                self._validate_url(url)

                # In the installed MCP SDK version, streamable_http_client()
                # does not accept a headers argument. Do not silently ignore
                # configured authentication headers.
                if headers:
                    raise ValueError(
                        "HTTP headers are not supported by the current "
                        "Streamable HTTP transport configuration"
                    )

                read_stream, write_stream = await exit_stack.enter_async_context(
                    streamable_http_client(url)
                )
            else:
                raise ValueError(f"Unsupported transport type: {transport_type}")

            session = await exit_stack.enter_async_context(
                ClientSession(read_stream, write_stream)
            )

            await asyncio.wait_for(session.initialize(), timeout=15.0)
            tools_result = await asyncio.wait_for(
                session.list_tools(),
                timeout=10.0,
            )

            discovered_tools = [
                MCPTool(
                    name=tool.name,
                    description=tool.description or "",
                    input_schema=(
                        tool.input_schema
                        if isinstance(tool.input_schema, dict)
                        else {}
                    ),
                    server_name=server_name,
                    server_id=server_id,
                    is_sensitive=is_sensitive,
                )
                for tool in getattr(tools_result, "tools", [])
            ]

            self._tool_catalog[server_id] = discovered_tools
            self._server_statuses[server_id] = {
                "status": ServerStatusEnum.CONNECTED,
                "error_message": None,
                "tool_count": len(discovered_tools),
            }
            self._set_future_result(startup_future, discovered_tools)

            logger.info(
                "MCP server '%s' connected with %s tools",
                server_name,
                len(discovered_tools),
            )

            while True:
                request = await request_queue.get()
                active_request = request

                try:
                    request_type = request.get("type")

                    if request_type == "disconnect":
                        self._set_future_result(request["future"], True)
                        break

                    if request_type == "call_tool":
                        try:
                            result = await asyncio.wait_for(
                                session.call_tool(
                                    request["tool_name"],
                                    request.get("arguments") or {},
                                ),
                                timeout=request["timeout"],
                            )
                            self._set_future_result(request["future"], result)
                        except asyncio.CancelledError:
                            self._set_future_exception(
                                request["future"],
                                RuntimeError("MCP tool execution was cancelled"),
                            )
                            raise
                        except Exception as exc:
                            self._set_future_exception(request["future"], exc)
                    else:
                        self._set_future_exception(
                            request["future"],
                            ValueError(f"Unknown MCP request type: {request_type}"),
                        )
                finally:
                    request_queue.task_done()
                    active_request = None

        except asyncio.CancelledError:
            # A transport can raise cancellation while its own AnyIO task group
            # is unwinding after a failed connection attempt. Do not expose that
            # as cancellation of the FastAPI lifespan: callers waiting for
            # startup need an ordinary connection failure. The owner task still
            # re-raises cancellation so real task cancellation is preserved.
            if active_request is not None:
                future = active_request.get("future")
                if future is not None:
                    self._set_future_exception(
                        future,
                        RuntimeError("MCP server connection was cancelled"),
                    )
            if not startup_future.done():
                owner_failed = True
                self._server_statuses[server_id] = {
                    "status": ServerStatusEnum.ERROR,
                    "error_message": "MCP connection was cancelled during startup",
                    "tool_count": 0,
                }
                self._set_future_exception(
                    startup_future,
                    RuntimeError("MCP connection was cancelled during startup"),
                )
            raise

        except Exception as exc:
            owner_failed = True
            logger.exception("MCP owner task failed for server '%s'", server_name)

            if not startup_future.done():
                self._set_future_exception(startup_future, exc)

            self._server_statuses[server_id] = {
                "status": ServerStatusEnum.ERROR,
                "error_message": str(exc),
                "tool_count": 0,
            }
            raise

        finally:
            # Resolve queued requests so callers are never left waiting forever.
            while True:
                try:
                    pending = request_queue.get_nowait()
                except asyncio.QueueEmpty:
                    break
                else:
                    try:
                        future = pending.get("future")
                        if future is not None:
                            self._set_future_exception(
                                future,
                                RuntimeError(
                                    f"MCP server '{server_name}' is no longer available"
                                ),
                            )
                    finally:
                        request_queue.task_done()

            try:
                await exit_stack.aclose()

            except asyncio.CancelledError:
                # Preserve genuine cancellation of the owner/application task.
                raise

            except Exception:
                logger.exception(
                    "Failed to close MCP connection for '%s'",
                    server_name,
                )
                if not owner_failed:
                    owner_failed = True
                    self._server_statuses[server_id] = {
                        "status": ServerStatusEnum.ERROR,
                        "error_message": "Failed to close MCP connection",
                        "tool_count": 0,
                    }

            except BaseExceptionGroup:
                # A transport's internal task group may report child cancellation
                # during cleanup. Preserve actual cancellation of the owner task.
                current_task = asyncio.current_task()
                if current_task is not None and current_task.cancelling():
                    raise

                logger.exception(
                    "MCP transport cleanup raised a BaseExceptionGroup for '%s'",
                    server_name,
                )
                if not owner_failed:
                    owner_failed = True
                    self._server_statuses[server_id] = {
                        "status": ServerStatusEnum.ERROR,
                        "error_message": "MCP transport cleanup failed",
                        "tool_count": 0,
                    }

            self._tool_catalog.pop(server_id, None)

            if not owner_failed:
                self._server_statuses[server_id] = {
                    "status": ServerStatusEnum.DISCONNECTED,
                    "error_message": None,
                    "tool_count": 0,
                }

            logger.info("MCP owner task stopped for '%s'", server_name)

    def get_server_status(self, server_id: str) -> Dict[str, Any]:
        return self._server_statuses.get(
            server_id,
            {
                "status": ServerStatusEnum.DISCONNECTED,
                "error_message": None,
                "tool_count": 0,
            },
        )

    def is_connected(self, server_id: str) -> bool:
        task = self._owner_tasks.get(server_id)
        return (
            task is not None
            and not task.done()
            and self.get_server_status(server_id)["status"]
            == ServerStatusEnum.CONNECTED
        )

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
        is_sensitive: bool = False,
    ) -> List[MCPTool]:
        """Start a server owner task and wait for initialization/tool discovery."""
        transport = self._normalise_transport(transport_type)

        if transport == TransportTypeEnum.STDIO.value:
            if not command or not command.strip():
                raise ValueError("Command cannot be empty")
            self._validate_command(command)
        elif transport == TransportTypeEnum.STREAMABLE_HTTP.value:
            if not url or not url.strip():
                raise ValueError("URL cannot be empty")
            self._validate_url(url)
            if headers:
                raise ValueError(
                    "HTTP headers are not supported by the current "
                    "Streamable HTTP transport configuration"
                )
        else:
            raise ValueError(f"Unsupported transport type: {transport_type}")

        # Reconnects first shut down the previous owner task.
        if server_id in self._owner_tasks:
            await self.disconnect_server(server_id)

        loop = asyncio.get_running_loop()
        request_queue: asyncio.Queue = asyncio.Queue()
        startup_future = loop.create_future()

        async with self._get_lock():
            self._server_statuses[server_id] = {
                "status": ServerStatusEnum.CONNECTING,
                "error_message": None,
                "tool_count": 0,
            }
            self._server_names_to_ids[server_name] = server_id
            self._request_queues[server_id] = request_queue

            owner_task = asyncio.create_task(
                self._server_owner(
                    server_id=server_id,
                    server_name=server_name,
                    transport_type=transport,
                    command=command,
                    args=args,
                    url=url,
                    env=env,
                    headers=headers,
                    is_sensitive=is_sensitive,
                    request_queue=request_queue,
                    startup_future=startup_future,
                ),
                name=f"mcp-owner-{server_id}",
            )
            self._owner_tasks[server_id] = owner_task

        try:
            return await asyncio.wait_for(
                asyncio.shield(startup_future),
                timeout=30.0,
            )
        except BaseException as exc:
            if not isinstance(exc, asyncio.CancelledError):
                self._server_statuses[server_id] = {
                    "status": ServerStatusEnum.ERROR,
                    "error_message": str(exc),
                    "tool_count": 0,
                }

            owner_task.cancel()
            try:
                await owner_task
            except asyncio.CancelledError:
                pass
            except Exception:
                pass

            self._owner_tasks.pop(server_id, None)
            self._request_queues.pop(server_id, None)

            if isinstance(exc, asyncio.CancelledError):
                raise
            raise

    async def disconnect_server(self, server_id: str) -> None:
        """Gracefully stop a server; cancel its owner if graceful stop times out."""
        owner_task = self._owner_tasks.get(server_id)
        request_queue = self._request_queues.get(server_id)

        if owner_task is None:
            self._tool_catalog.pop(server_id, None)
            current = self._server_statuses.get(server_id, {})
            if current.get("status") != ServerStatusEnum.ERROR:
                self._server_statuses[server_id] = {
                    "status": ServerStatusEnum.DISCONNECTED,
                    "error_message": None,
                    "tool_count": 0,
                }
            return

        if owner_task.done():
            # Retrieve a stored exception to avoid an unobserved-task warning.
            try:
                owner_task.result()
            except (asyncio.CancelledError, Exception):
                pass

            self._owner_tasks.pop(server_id, None)
            self._request_queues.pop(server_id, None)
            self._tool_catalog.pop(server_id, None)

            current = self._server_statuses.get(server_id, {})
            if current.get("status") != ServerStatusEnum.ERROR:
                self._server_statuses[server_id] = {
                    "status": ServerStatusEnum.DISCONNECTED,
                    "error_message": None,
                    "tool_count": 0,
                }
            return

        disconnect_future = asyncio.get_running_loop().create_future()

        try:
            if request_queue is None:
                owner_task.cancel()
            else:
                await request_queue.put(
                    {
                        "type": "disconnect",
                        "future": disconnect_future,
                    }
                )
                await asyncio.wait_for(disconnect_future, timeout=10.0)

            await asyncio.wait_for(owner_task, timeout=10.0)

        except asyncio.TimeoutError:
            logger.warning(
                "Graceful disconnect timed out for server %s; cancelling owner task",
                server_id,
            )
            owner_task.cancel()
            try:
                await owner_task
            except asyncio.CancelledError:
                pass
            except Exception:
                logger.exception(
                    "MCP owner task failed while disconnecting server %s",
                    server_id,
                )
        except asyncio.CancelledError:
            owner_task.cancel()
            try:
                await owner_task
            except (asyncio.CancelledError, Exception):
                pass
            raise
        except Exception:
            logger.exception(
                "MCP owner task ended with an error while disconnecting server %s",
                server_id,
            )
        finally:
            self._owner_tasks.pop(server_id, None)
            self._request_queues.pop(server_id, None)
            self._tool_catalog.pop(server_id, None)

            current = self._server_statuses.get(server_id, {})
            if current.get("status") != ServerStatusEnum.ERROR:
                self._server_statuses[server_id] = {
                    "status": ServerStatusEnum.DISCONNECTED,
                    "error_message": None,
                    "tool_count": 0,
                }

            logger.info("Server %s disconnected", server_id)

    def get_server_tools(self, server_id: str) -> List[MCPTool]:
        return self._tool_catalog.get(server_id, [])

    def get_all_tools(self, search: Optional[str] = None) -> List[MCPTool]:
        """Return tools from all connected servers, optionally filtered by text."""
        all_tools: List[MCPTool] = []
        for server_tools in self._tool_catalog.values():
            all_tools.extend(server_tools)

        if search and search.strip():
            query = search.lower().strip()
            all_tools = [
                tool
                for tool in all_tools
                if query in tool.name.lower()
                or query in tool.description.lower()
                or query in tool.server_name.lower()
            ]

        return all_tools

    async def call_tool(
        self,
        server_id_or_name: str,
        tool_name: str,
        arguments: Optional[Dict[str, Any]] = None,
        timeout: float = 30.0,
    ) -> Dict[str, Any]:
        """Queue a tool call for the task that owns the MCP session."""
        if timeout <= 0:
            raise ValueError("Tool timeout must be greater than zero")

        server_id = server_id_or_name
        if server_id not in self._owner_tasks:
            server_id = self._server_names_to_ids.get(
                server_id_or_name,
                server_id_or_name,
            )

        owner_task = self._owner_tasks.get(server_id)
        request_queue = self._request_queues.get(server_id)

        if (
            owner_task is None
            or owner_task.done()
            or request_queue is None
            or not self.is_connected(server_id)
        ):
            raise RuntimeError(
                f"Server '{server_id_or_name}' is not connected"
            )

        result_future = asyncio.get_running_loop().create_future()
        await request_queue.put(
            {
                "type": "call_tool",
                "tool_name": tool_name,
                "arguments": arguments or {},
                "timeout": timeout,
                "future": result_future,
            }
        )

        try:
            result = await asyncio.wait_for(
                result_future,
                timeout=timeout + 5.0,
            )
        except asyncio.TimeoutError as exc:
            raise TimeoutError(
                f"Tool execution timed out after {timeout} seconds"
            ) from exc

        content_list = []
        for item in getattr(result, "content", None) or []:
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
            "text": (
                content_list[0]["text"]
                if content_list and content_list[0].get("type") == "text"
                else str(result)
            ),
        }

    async def cleanup_all(self) -> None:
        """Disconnect all active MCP servers during application shutdown."""
        server_ids = list(self._owner_tasks.keys())

        for server_id in server_ids:
            try:
                await self.disconnect_server(server_id)
            except Exception:
                logger.exception(
                    "Error cleaning up MCP server %s",
                    server_id,
                )

        logger.info("All MCP sessions cleaned up.")


# Global singleton used by the FastAPI application.
mcp_manager = MCPClientManager()
