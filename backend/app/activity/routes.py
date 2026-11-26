from typing import Optional
from fastapi import APIRouter, Query
from .repository import activity_repository

router = APIRouter(prefix="/api/activity", tags=["activity"])

@router.get("")
async def list_activity(limit: int = Query(default=100, ge=1, le=500), conversation_id: Optional[str] = None):
    rows = await activity_repository.list(limit=limit, conversation_id=conversation_id)
    return {"items": rows, "count": len(rows)}
