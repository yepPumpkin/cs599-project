from types import SimpleNamespace

from src.tools import llm_adapter


class FakeUsage:
    def model_dump(self):
        return {"input_tokens": 20, "output_tokens": 10, "total_tokens": 30}


class FakeResponses:
    def __init__(self, parsed):
        self.parsed = parsed
        self.last_kwargs = None

    def parse(self, **kwargs):
        self.last_kwargs = kwargs
        return SimpleNamespace(id="resp_sdk_contract", output_parsed=self.parsed, usage=FakeUsage())


def _configure_openai(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-never-sent")
    monkeypatch.setenv("OPENAI_MODEL", "test-model")
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    monkeypatch.setenv("VISION_PROVIDER", "openai")


def test_openai_responses_structured_mission_contract(monkeypatch):
    _configure_openai(monkeypatch)
    parsed = llm_adapter.MissionAnalysis(targets=["power_room"], constraints=["返航"], must_return_home=True,
                                         avoid_obstacles=True, rationale="识别到配电房与返航要求")
    responses = FakeResponses(parsed)
    monkeypatch.setattr(llm_adapter, "_client", lambda _settings: SimpleNamespace(responses=responses))
    plan, trace = llm_adapter.analyze_mission_with_llm("检查配电房并返航")
    assert plan["parser"] == "llm_structured_output"
    assert trace["request_id"] == "resp_sdk_contract"
    assert trace["usage"]["total_tokens"] == 30
    assert responses.last_kwargs["text_format"] is llm_adapter.MissionAnalysis


def test_openai_responses_vision_contract(monkeypatch, tmp_path):
    _configure_openai(monkeypatch)
    monkeypatch.setenv("ENABLE_VISION_ANALYSIS", "true")
    image = tmp_path / "scene.png"
    image.write_bytes(b"not-a-real-image-but-valid-for-data-url-contract")
    parsed = llm_adapter.SceneAnalysis(scene_summary="测试场景", detected_targets=[
        llm_adapter.VisualTarget(id="transformer", label="变压器", x_norm=500, y_norm=250,
                                 confidence=.9, evidence="设备轮廓")])
    responses = FakeResponses(parsed)
    monkeypatch.setattr(llm_adapter, "_client", lambda _settings: SimpleNamespace(responses=responses))
    scene, trace = llm_adapter.analyze_scene_with_llm(str(image), ["transformer"])
    content = responses.last_kwargs["input"][0]["content"]
    assert content[1]["type"] == "input_image"
    assert content[1]["image_url"].startswith("data:image/png;base64,")
    assert scene["detected_targets"][0]["id"] == "transformer"
    assert trace["fallback"] is False


def test_provider_errors_redact_key_fragments():
    fake_key = "sk-" + "secret123456"
    message = llm_adapter.safe_error(RuntimeError(f"Incorrect key {fake_key} and retry"))
    assert "secret123456" not in message
    assert "sk-***" in message
