import pytest
from backend.app.config import settings
from backend.app.api.settings_api import get_settings, update_settings, SettingsUpdate

@pytest.mark.asyncio
async def test_secrets_are_never_exposed():
    orig_key = settings.GEMINI_API_KEY
    orig_secret = settings.PIPEDREAM_CLIENT_SECRET
    orig_id = settings.PIPEDREAM_CLIENT_ID

    try:
        settings.GEMINI_API_KEY = "super_secret_gemini_key_12345"
        settings.PIPEDREAM_CLIENT_SECRET = "super_secret_pipedream_secret_67890"
        settings.PIPEDREAM_CLIENT_ID = "pd_client_abc"

        res = await get_settings()
        res_dict = res.model_dump()

        # Verify flags exist but secrets are NOT exposed
        assert res_dict["has_gemini_key"] is True
        assert res_dict["has_pipedream_id"] is True
        assert res_dict["has_pipedream_secret"] is True
        assert "super_secret_gemini_key_12345" not in str(res_dict)
        assert "super_secret_pipedream_secret_67890" not in str(res_dict)
    finally:
        settings.GEMINI_API_KEY = orig_key
        settings.PIPEDREAM_CLIENT_SECRET = orig_secret
        settings.PIPEDREAM_CLIENT_ID = orig_id
