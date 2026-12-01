"""M7 APIs for inspecting plans and managing explicit persistent memory."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..agents.runtime import runtime

router = APIRouter(prefix="/api/agent", tags=["agent-runtime"])


class MemoryCreate(BaseModel):
    content: str = Field(min_length=1, max_length=2000)
    category: str = Field(default="general", max_length=40)


class StepUpdate(BaseModel):
    status: str
    result: str | None = None
    error: str | None = None


@router.get("/plans")
async def list_plans(conversation_id: str | None = None):
    return await runtime.list_plans(conversation_id)


@router.get("/plans/{plan_id}")
async def get_plan(plan_id: str):
    plan = await runtime.get_plan(plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    return plan


@router.patch("/plans/{plan_id}/steps/{step_number}")
async def update_plan_step(plan_id: str, step_number: int, payload: StepUpdate):
    try:
        plan = await runtime.update_step(plan_id, step_number, payload.status,
                                         payload.result, payload.error)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not plan:
        raise HTTPException(status_code=404, detail="Plan or step not found")
    return plan


@router.get("/memories")
async def list_memories():
    return await runtime.list_memories()


@router.post("/memories")
async def create_memory(payload: MemoryCreate):
    try:
        return await runtime.add_memory(payload.content, payload.category)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/memories/{memory_id}")
async def delete_memory(memory_id: str):
    if not await runtime.delete_memory(memory_id):
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"deleted": True, "id": memory_id}
