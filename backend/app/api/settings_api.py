from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional
from ..config import settings
from ..llm.gemini_provider import GeminiProvider

router = APIRouter(prefix="/api/settings", tags=["settings"])

class SettingsResponse(BaseModel):
    has_gemini_key: bool
    gemini_model: str
    has_pipedream_id: bool
    has_pipedream_secret: bool
    pipedream_project_id: str
    pipedream_environment: str

class SettingsUpdate(BaseModel):
    gemini_api_key: Optional[str] = None
    gemini_model: Optional[str] = None
    pipedream_client_id: Optional[str] = None
    pipedream_client_secret: Optional[str] = None
    pipedream_project_id: Optional[str] = None
    pipedream_environment: Optional[str] = None

@router.get("", response_model=SettingsResponse)
async def get_settings():
    # Never expose the actual secret values, only flags indicating their presence
    return SettingsResponse(
        has_gemini_key=bool(settings.GEMINI_API_KEY.strip()),
        gemini_model=settings.GEMINI_MODEL,
        has_pipedream_id=bool(settings.PIPEDREAM_CLIENT_ID.strip()),
        has_pipedream_secret=bool(settings.PIPEDREAM_CLIENT_SECRET.strip()),
        pipedream_project_id=settings.PIPEDREAM_PROJECT_ID,
        pipedream_environment=settings.PIPEDREAM_ENVIRONMENT
    )

@router.post("", response_model=SettingsResponse)
async def update_settings(update: SettingsUpdate):
    if update.gemini_api_key is not None:
        settings.GEMINI_API_KEY = update.gemini_api_key
    if update.gemini_model is not None:
        settings.GEMINI_MODEL = update.gemini_model
    if update.pipedream_client_id is not None:
        settings.PIPEDREAM_CLIENT_ID = update.pipedream_client_id
    if update.pipedream_client_secret is not None:
        settings.PIPEDREAM_CLIENT_SECRET = update.pipedream_client_secret
    if update.pipedream_project_id is not None:
        settings.PIPEDREAM_PROJECT_ID = update.pipedream_project_id
    if update.pipedream_environment is not None:
        settings.PIPEDREAM_ENVIRONMENT = update.pipedream_environment

    return await get_settings()
