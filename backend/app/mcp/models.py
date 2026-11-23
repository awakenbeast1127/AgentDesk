from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum

class ServerStatusEnum(str, Enum):
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    ERROR = "error"

class TransportTypeEnum(str, Enum):
    STDIO = "stdio"
    STREAMABLE_HTTP = "streamable_http"

class MCPTool(BaseModel):
    name: str
    description: str = ""
    input_schema: Dict[str, Any] = Field(default_factory=dict)
    server_name: str
    server_id: str
    is_sensitive: bool = False

class MCPServerConfig(BaseModel):
    id: str
    name: str
    transport_type: TransportTypeEnum
    command: Optional[str] = None
    args: Optional[List[str]] = None
    url: Optional[str] = None
    env: Optional[Dict[str, str]] = None
    headers: Optional[Dict[str, str]] = None
    is_enabled: bool = True
    is_sensitive: bool = False
    status: ServerStatusEnum = ServerStatusEnum.DISCONNECTED
    error_message: Optional[str] = None
    tool_count: int = 0
    tools: Optional[List[MCPTool]] = None

class ServerCreateRequest(BaseModel):
    name: str
    transport_type: TransportTypeEnum
    command: Optional[str] = None
    args: Optional[List[str]] = None
    url: Optional[str] = None
    env: Optional[Dict[str, str]] = None
    headers: Optional[Dict[str, str]] = None
    is_sensitive: bool = False

class ToolExecutionRequest(BaseModel):
    server_id: Optional[str] = None
    server_name: Optional[str] = None
    tool_name: str
    arguments: Dict[str, Any] = Field(default_factory=dict)
