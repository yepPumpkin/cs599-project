import pytest


@pytest.fixture(autouse=True)
def disable_real_api_calls(monkeypatch):
    """Unit tests must never consume a developer's real API credits."""
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "")
    monkeypatch.setenv("LLM_REQUIRED", "false")
    monkeypatch.setenv("VISION_REQUIRED", "false")
