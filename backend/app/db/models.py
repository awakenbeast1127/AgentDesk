from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime

class MessageCreate(BaseModel):
    role: str
    content: str
    tool_calls_json: Optional[str] = None
    tool_call_id: Optional[str] = None

class MessageResponse(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    tool_calls_json: Optional[str] = None
    tool_call_id: Optional[str] = None
    created_at: str

class ConversationCreate(BaseModel):
    title: Optional[str] = "New Chat"

class ConversationResponse(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str
    messages: Optional[List[MessageResponse]] = None

class MCPServerCreate(BaseModel):
    name: str
    transport_type: str = "stdio" # 'stdio' | 'streamable_http' | 'sse'
    command: Optional[str] = None
    args: Optional[List[str]] = None
    url: Optional[str] = None
    env: Optional[Dict[str, str]] = None
    headers: Optional[Dict[str, str]] = None
    is_sensitive: bool = False

class MCPServerResponse(BaseModel):
    id: str
    name: str
    transport_type: str
    command: Optional[str] = None
    args: Optional[List[str]] = None
    url: Optional[str] = None
    is_enabled: bool
    is_sensitive: bool
    status: str = "disconnected" # 'connected' | 'disconnected' | 'connecting' | 'error'
    created_at: str
    tool_count: int = 0
