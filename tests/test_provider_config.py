from src.tools import llm_adapter


def test_openai_compatible_deepseek_config_is_detected(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "compat-test-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://api.deepseek.com/v1")
    monkeypatch.setenv("OPENAI_MODEL", "deepseek-chat")
    monkeypatch.setenv("DEEPSEEK_MODEL", "deepseek-chat")
    monkeypatch.setenv("OPENAI_VISION_MODEL", "")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    status = llm_adapter.get_llm_status()
    assert status["provider"] == "deepseek"
    assert status["model"] == "deepseek-chat"
    assert status["configured"] is True
    assert status["vision_available"] is False


def test_separate_compatible_vision_reuses_text_credentials(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "compat-test-key")
    monkeypatch.setenv("OPENAI_BASE_URL", "https://api.deepseek.com/v1")
    monkeypatch.setenv("OPENAI_MODEL", "deepseek-chat")
    monkeypatch.setenv("OPENAI_VISION_MODEL", "vision-test-model")
    monkeypatch.setenv("ENABLE_VISION_ANALYSIS", "true")
    monkeypatch.delenv("VISION_PROVIDER", raising=False)
    status = llm_adapter.get_llm_status()
    assert status["vision_provider"] == "openai_compatible"
    assert status["vision_model"] == "vision-test-model"
    assert status["vision_available"] is True
