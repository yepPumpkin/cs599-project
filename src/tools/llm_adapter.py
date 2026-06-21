"""Real LLM/VLM provider integration with explicit, auditable fallback."""

from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
import time
from pathlib import Path
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from src.agent.prompts import MISSION_PARSE_PROMPT

TARGET_IDS = Literal["power_room", "transformer", "solar_panel", "parking_lot"]


class MissionAnalysis(BaseModel):
    mission_type: str = "电力巡检"
    targets: List[TARGET_IDS]
    constraints: List[str] = Field(default_factory=list)
    must_return_home: bool
    avoid_obstacles: bool = True
    need_safety_check: bool = True
    need_report: bool = True
    rationale: str = Field(description="简短说明如何从用户指令得到这些字段")


class VisualTarget(BaseModel):
    id: TARGET_IDS
    label: str
    x_norm: int = Field(ge=0, le=1000, description="目标中心横坐标，图像左侧为 0")
    y_norm: int = Field(ge=0, le=1000, description="目标中心纵坐标，图像顶部为 0")
    confidence: float = Field(ge=0, le=1)
    evidence: str


class VisualObstacle(BaseModel):
    id: str
    label: str
    x1_norm: int = Field(ge=0, le=1000)
    y1_norm: int = Field(ge=0, le=1000)
    x2_norm: int = Field(ge=0, le=1000)
    y2_norm: int = Field(ge=0, le=1000)
    confidence: float = Field(ge=0, le=1)


class SceneAnalysis(BaseModel):
    scene_summary: str
    detected_targets: List[VisualTarget] = Field(default_factory=list)
    obstacles: List[VisualObstacle] = Field(default_factory=list)
    home_x_norm: int = Field(default=70, ge=0, le=1000)
    home_y_norm: int = Field(default=880, ge=0, le=1000)
    uncertainty_notes: List[str] = Field(default_factory=list)


class LLMUnavailable(RuntimeError):
    pass


def safe_error(error: Exception) -> str:
    """Return an audit-friendly error without credential fragments."""
    message = re.sub(r"sk-[A-Za-z0-9_*\-]+", "sk-***", str(error))
    return f"{type(error).__name__}: {message[:400]}"


_ENV_LOADED = False


def _load_env() -> None:
    global _ENV_LOADED
    if _ENV_LOADED:
        return
    try:
        from dotenv import load_dotenv
        # Project-local .env intentionally overrides stale machine-level demo keys.
        load_dotenv(override=True)
    except ImportError:
        pass
    _ENV_LOADED = True


_load_env()


def _settings() -> dict:
    _load_env()
    requested = os.getenv("LLM_PROVIDER", "auto").strip().lower()
    openai_key, deepseek_key = os.getenv("OPENAI_API_KEY", "").strip(), os.getenv("DEEPSEEK_API_KEY", "").strip()
    openai_base_url = os.getenv("OPENAI_BASE_URL", "").strip()
    deepseek_compat = "deepseek" in openai_base_url.lower()
    if requested == "auto":
        provider = "deepseek" if deepseek_key or (openai_key and deepseek_compat) else ("openai" if openai_key else "none")
    elif requested == "openai" and deepseek_compat:
        # Common OpenAI-compatible DeepSeek configuration.
        provider = "deepseek"
    else:
        provider = requested
    key = openai_key if provider == "openai" else ((deepseek_key or openai_key) if provider == "deepseek" else "")
    model = (os.getenv("OPENAI_MODEL", "gpt-4.1-mini") if provider == "openai"
             else os.getenv("DEEPSEEK_MODEL", os.getenv("OPENAI_MODEL", "deepseek-chat")))
    return {"provider": provider, "api_key": key, "model": model,
            "base_url": os.getenv("DEEPSEEK_BASE_URL", openai_base_url or "https://api.deepseek.com"),
            "required": os.getenv("LLM_REQUIRED", "false").lower() in ("1", "true", "yes"),
            "vision_enabled": os.getenv("ENABLE_VISION_ANALYSIS", "true").lower() in ("1", "true", "yes"),
            "vision_required": os.getenv("VISION_REQUIRED", "false").lower() in ("1", "true", "yes")}


def _vision_settings(text_settings=None) -> dict:
    text_settings = text_settings or _settings()
    requested = os.getenv("VISION_PROVIDER", "auto").strip().lower()
    legacy_model = os.getenv("OPENAI_VISION_MODEL", "").strip()
    enabled = os.getenv("ENABLE_VISION_ANALYSIS", "true").lower() in ("1", "true", "yes")
    if not enabled or requested in ("none", "disabled", "off"):
        return {"provider": "none", "api_key": "", "model": "", "base_url": "", "enabled": False,
                "reason": "ENABLE_VISION_ANALYSIS 已关闭"}
    if requested == "auto":
        if text_settings["provider"] == "openai":
            provider = "openai"
        elif legacy_model and text_settings.get("base_url"):
            provider = "openai_compatible"
        else:
            provider = "none"
    else:
        provider = requested
    if provider == "openai":
        key = os.getenv("VISION_API_KEY", "").strip() or os.getenv("OPENAI_API_KEY", "").strip()
        model = os.getenv("VISION_MODEL", "").strip() or os.getenv("OPENAI_VISION_MODEL", "gpt-4.1-mini").strip()
        base_url = ""
    elif provider in ("openai_compatible", "compatible"):
        provider = "openai_compatible"
        key = os.getenv("VISION_API_KEY", "").strip() or text_settings.get("api_key", "")
        model = os.getenv("VISION_MODEL", "").strip() or legacy_model
        base_url = os.getenv("VISION_BASE_URL", "").strip() or text_settings.get("base_url", "")
    else:
        return {"provider": "none", "api_key": "", "model": "", "base_url": "", "enabled": enabled,
                "reason": "文本供应商不提供已配置的图片接口；请设置 VISION_PROVIDER"}
    missing = []
    if not key:
        missing.append("VISION_API_KEY")
    if not model:
        missing.append("VISION_MODEL")
    if provider == "openai_compatible" and not base_url:
        missing.append("VISION_BASE_URL")
    return {"provider": provider, "api_key": key, "model": model, "base_url": base_url, "enabled": enabled,
            "reason": ("缺少 " + ", ".join(missing)) if missing else ""}


def get_llm_status() -> dict:
    settings = _settings()
    vision = _vision_settings(settings)
    configured = bool(settings["api_key"] and settings["provider"] in ("openai", "deepseek"))
    return {"provider": settings["provider"], "model": settings["model"], "configured": configured,
            "required": settings["required"],
            "vision_required": settings["vision_required"],
            "vision_provider": vision["provider"], "vision_model": vision["model"],
            "vision_reason": vision["reason"],
            "vision_available": bool(vision["enabled"] and vision["api_key"] and vision["model"] and
                                     (vision["provider"] == "openai" or vision["base_url"]))}


def _usage_dict(usage) -> dict:
    if usage is None:
        return {}
    if hasattr(usage, "model_dump"):
        return usage.model_dump()
    return {name: getattr(usage, name) for name in ("input_tokens", "output_tokens", "total_tokens", "prompt_tokens", "completion_tokens") if hasattr(usage, name)}


def _meta(provider: str, model: str, started: float, response=None) -> dict:
    return {"provider": provider, "model": model, "request_id": getattr(response, "id", None),
            "latency_ms": round((time.perf_counter() - started) * 1000),
            "usage": _usage_dict(getattr(response, "usage", None)), "fallback": False}


def _client(settings):
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise LLMUnavailable("未安装 openai SDK，请执行 pip install -r requirements.txt") from exc
    kwargs = {"api_key": settings["api_key"], "timeout": 45.0, "max_retries": 1}
    if settings.get("base_url"):
        kwargs["base_url"] = settings["base_url"]
    return OpenAI(**kwargs)


def analyze_mission_with_llm(user_input: str) -> tuple[dict, dict]:
    settings = _settings()
    if not settings["api_key"] or settings["provider"] not in ("openai", "deepseek"):
        raise LLMUnavailable("未配置 OPENAI_API_KEY 或 DEEPSEEK_API_KEY")
    client, started = _client(settings), time.perf_counter()
    system = MISSION_PARSE_PROMPT + "\n目标 ID 只允许 power_room、transformer、solar_panel、parking_lot。必须忠实于用户原文，不得添加未提到的目标。"
    if settings["provider"] == "openai":
        response = client.responses.parse(model=settings["model"],
            input=[{"role": "system", "content": system}, {"role": "user", "content": user_input}],
            text_format=MissionAnalysis)
        parsed = response.output_parsed
        if parsed is None:
            raise LLMUnavailable("OpenAI 返回中没有可解析的结构化任务")
    else:
        response = client.chat.completions.create(model=settings["model"], response_format={"type": "json_object"},
            messages=[{"role": "system", "content": system + "\n只输出符合以下 JSON Schema 的 JSON：\n" + json.dumps(MissionAnalysis.model_json_schema(), ensure_ascii=False)},
                      {"role": "user", "content": user_input}])
        content = response.choices[0].message.content or "{}"
        parsed = MissionAnalysis.model_validate_json(content)
    plan = parsed.model_dump()
    plan["parser"] = "llm_structured_output"
    return plan, _meta(settings["provider"], settings["model"], started, response)


def _image_data_url(image_path: str) -> str:
    path = Path(image_path)
    if not path.exists():
        raise LLMUnavailable(f"场景图片不存在：{path}")
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def analyze_scene_with_llm(image_path: str, target_ids: List[str]) -> tuple[dict, dict]:
    settings = _vision_settings()
    if not settings["enabled"] or settings["provider"] == "none":
        raise LLMUnavailable(settings["reason"] or "未配置视觉供应商")
    if not settings["api_key"] or not settings["model"]:
        raise LLMUnavailable(settings["reason"] or "视觉供应商配置不完整")
    client, started = _client(settings), time.perf_counter()
    prompt = f"""分析这张无人机电力巡检场景图。任务所需目标 ID：{target_ids}。
只报告图中有可见依据的配电房(power_room)、变压器(transformer)、光伏板(solar_panel)、停车场(parking_lot)。
坐标使用 0-1000 归一化图像坐标，左上角为 (0,0)。同时用矩形框标出建筑物、施工区等不可穿越障碍物。
home 坐标选择图中明确起降点；若没有，选择左下方开阔位置。不要把文字标签本身当成设施。"""
    image_url = _image_data_url(image_path)
    if settings["provider"] == "openai":
        response = client.responses.parse(model=settings["model"],
            input=[{"role": "user", "content": [{"type": "input_text", "text": prompt},
                                                {"type": "input_image", "image_url": image_url, "detail": "high"}]}],
            text_format=SceneAnalysis)
        parsed = response.output_parsed
        if parsed is None:
            raise LLMUnavailable("OpenAI 返回中没有可解析的视觉结果")
    else:
        schema_prompt = prompt + "\n只输出符合以下 JSON Schema 的 JSON：\n" + json.dumps(SceneAnalysis.model_json_schema(), ensure_ascii=False)
        response = client.chat.completions.create(model=settings["model"], response_format={"type": "json_object"},
            messages=[{"role": "user", "content": [{"type": "text", "text": schema_prompt},
                                                       {"type": "image_url", "image_url": {"url": image_url, "detail": "high"}}]}])
        parsed = SceneAnalysis.model_validate_json(response.choices[0].message.content or "{}")
    result = parsed.model_dump()
    result["coordinate_system"] = "normalized_top_left_1000"
    return result, _meta(settings["provider"], settings["model"], started, response)


def scene_to_map(scene: dict, target_ids: List[str], width: int = 680, height: int = 430, confidence: float = .45) -> dict:
    """Convert validated VLM normalized coordinates to the planning map."""
    targets = []
    for item in scene.get("detected_targets", []):
        if item["id"] in target_ids and item.get("confidence", 0) >= confidence:
            targets.append({"id": item["id"], "label": item["label"],
                            "coord": [round(item["x_norm"] / 1000 * width), round((1000 - item["y_norm"]) / 1000 * height)],
                            "type": "inspection_target", "confidence": item["confidence"], "evidence": item["evidence"], "source": "vlm"})
    obstacles = []
    for item in scene.get("obstacles", []):
        if item.get("confidence", 0) < confidence:
            continue
        left, right = sorted((item["x1_norm"] / 1000 * width, item["x2_norm"] / 1000 * width))
        bottom, top = sorted(((1000 - item["y1_norm"]) / 1000 * height, (1000 - item["y2_norm"]) / 1000 * height))
        obstacles.append({"id": item["id"], "label": item["label"], "confidence": item["confidence"],
                          "source": "vlm", "polygon": [[round(left), round(bottom)], [round(right), round(bottom)],
                                                         [round(right), round(top)], [round(left), round(top)]]})
    home = {"id": "start", "label": "起降点（VLM）", "aliases": ["home"],
            "coord": [round(scene.get("home_x_norm", 70) / 1000 * width), round((1000 - scene.get("home_y_norm", 880)) / 1000 * height)],
            "type": "home", "source": "vlm"}
    return {"home": home, "targets": targets, "obstacles": obstacles}
