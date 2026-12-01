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
