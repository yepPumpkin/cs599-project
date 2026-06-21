from pathlib import Path
from typing import Any, Dict

from src.agent.prompts import TARGET_KEYWORDS
from src.agent.state import MissionState
from src.tools.report_generator import generate_report
from src.tools.route_planner import plan_route
from src.tools.safety_checker import check_safety
from src.tools.target_selector import select_targets
from src.tools.llm_adapter import (LLMUnavailable, analyze_mission_with_llm,
                                   analyze_scene_with_llm, get_llm_status,
                                   safe_error, scene_to_map)

ROOT = Path(__file__).resolve().parents[2]
POINTS_PATH = ROOT / "src/data/electric_patrol_points.json"
RULES_PATH = ROOT / "src/data/safety_rules.json"
ROUTE_IMAGE = ROOT / "docs/images/route_result.png"


def _log(state, agent, action, message, status="success"):
    state.setdefault("tool_logs", []).append({"agent": agent, "action": action, "status": status, "message": message})


def parse_mission(text: str) -> Dict[str, Any]:
    lowered = text.lower()
    targets = [key for key, aliases in TARGET_KEYWORDS.items() if any(alias.lower() in lowered for alias in aliases)]
    return {"mission_type": "电力巡检", "targets": targets,
            "constraints": [name for name, present in (("避开障碍物", any(k in text for k in ("避开", "绕开", "禁飞"))), ("路径尽量短", "尽量短" in text), ("返回起点", any(k in text for k in ("返回起点", "返航")))) if present],
            "must_return_home": any(k in text for k in ("返回起点", "返航", "返回出发点")),
            "avoid_obstacles": any(k in text for k in ("避开", "绕开", "禁飞")), "need_safety_check": True, "need_report": True,
            "parser": "rule_fallback"}


def parse_mission_node(state: MissionState):
    state.setdefault("llm_trace", [])
    try:
        state["mission_plan"], trace = analyze_mission_with_llm(state.get("user_input", ""))
        trace["stage"] = "mission_understanding"
        state["llm_trace"].append(trace)
        state["execution_mode"] = "LIVE_LLM"
        _log(state, "Planner Agent", "llm_parse_mission",
             f"真实模型解析完成：{trace['provider']}/{trace['model']}，{trace['latency_ms']} ms，请求 {trace.get('request_id')}")
    except Exception as exc:
        status = get_llm_status()
        if status["required"]:
            raise RuntimeError(f"LLM_REQUIRED=true，任务解析模型调用失败：{safe_error(exc)}") from exc
        state["mission_plan"] = parse_mission(state.get("user_input", ""))
        state["execution_mode"] = "OFFLINE_FALLBACK"
        state["llm_trace"].append({"stage": "mission_understanding", "provider": status["provider"],
                                   "model": status["model"], "fallback": True, "error": safe_error(exc)})
        _log(state, "Planner Agent", "rule_fallback",
             f"模型不可用，已明确降级为规则解析：{safe_error(exc)}", "warning")
    return state


def analyze_scene_node(state: MissionState):
    image_path = state.get("scene_image_path")
    status = get_llm_status()
    if not image_path:
        state["scene_analysis"] = {}
        _log(state, "Vision Agent", "skip_scene", "未提供场景图片，使用预标注点库", "warning")
        return state
    try:
        analysis, trace = analyze_scene_with_llm(image_path, state["mission_plan"].get("targets", []))
        trace["stage"] = "scene_understanding"
        state["scene_analysis"] = analysis
        state.setdefault("llm_trace", []).append(trace)
        state["execution_mode"] = "LIVE_MULTIMODAL"
        _log(state, "Vision Agent", "vlm_analyze_scene",
             f"真实视觉模型完成场景定位：{trace['model']}，识别 {len(analysis['detected_targets'])} 个设施、{len(analysis['obstacles'])} 个障碍物，{trace['latency_ms']} ms")
    except Exception as exc:
        if status.get("vision_required"):
            raise RuntimeError(f"VISION_REQUIRED=true，视觉模型调用失败：{safe_error(exc)}") from exc
        state["scene_analysis"] = {}
        state.setdefault("llm_trace", []).append({"stage": "scene_understanding", "provider": status["provider"],
                                                   "model": status["model"], "fallback": True, "error": safe_error(exc)})
        _log(state, "Vision Agent", "annotated_scene_fallback",
             f"视觉模型未生效，已明确使用预标注场景：{safe_error(exc)}", "warning")
    return state


def select_targets_node(state: MissionState):
    result = select_targets(state["mission_plan"], str(POINTS_PATH))
    if state.get("scene_analysis"):
        mapped = scene_to_map(state["scene_analysis"], state["mission_plan"].get("targets", []))
        detected = {item["id"]: item for item in mapped["targets"]}
        static = {item["id"]: item for item in result["selected_targets"] if item["id"] != "start"}
        selected, missing = [mapped["home"]], []
        for target_id in state["mission_plan"].get("targets", []):
            if target_id in detected:
                selected.append(detected[target_id])
            elif target_id in static:
                selected.append(static[target_id]); missing.append(target_id)
        if state["mission_plan"].get("must_return_home"):
            selected.append(mapped["home"].copy())
        state.update({"selected_targets": selected, "obstacles": mapped["obstacles"] or result["obstacles"]})
        mode = "VLM" if not missing else "VLM + 预标注补全"
        _log(state, "Target Tool", "select_visual_targets", f"{mode}：选中 {len(selected) - 1 - int(state['mission_plan'].get('must_return_home'))} 个目标")
        for target_id in missing:
            _log(state, "Target Tool", "hybrid_fallback", f"视觉模型未可靠定位 {target_id}，使用预标注坐标补全", "warning")
    else:
        state.update({"selected_targets": result["selected_targets"], "obstacles": result["obstacles"]})
        state.setdefault("tool_logs", []).append(result["tool_log"])
    for warning in result["warnings"]:
        _log(state, "Target Tool", "warning", warning, "warning")
    return state


def plan_route_node(state: MissionState):
    result = plan_route(state["selected_targets"], state.get("obstacles", []), str(ROUTE_IMAGE), state.get("scene_image_path"))
    state.update({key: result[key] for key in ("route_order", "route_points", "route_path", "total_distance", "output_image_path", "planner_backend", "route_metrics", "source_trace")})
    state.setdefault("tool_logs", []).append(result["tool_log"])
    return state


def check_safety_node(state: MissionState):
    route = {key: state.get(key) for key in ("route_order", "route_points", "route_path", "total_distance")}
    result = check_safety(route, str(RULES_PATH), state.get("obstacles", []))
    state["safety_result"], state["need_replan"] = result, result["need_replan"]
    state.setdefault("tool_logs", []).append(result["tool_log"])
    return state


def replan_route_node(state: MissionState):
    state["replan_count"] = state.get("replan_count", 0) + 1
    _log(state, "Route Tool", "replan_route", f"执行第 {state['replan_count']} 次重规划")
    return plan_route_node(state)


def generate_report_node(state: MissionState):
    _log(state, "Report Agent", "generate_report", "已生成 Markdown 任务报告")
    state["final_report"] = generate_report(state)
    return state


def _route_after_safety(state):
    if state.get("need_replan") and state.get("replan_count", 0) < 2:
        return "replan"
    return "report"


class FallbackWorkflow:
    def invoke(self, input_state: dict):
        state = dict(input_state)
        state.setdefault("tool_logs", []); state.setdefault("replan_count", 0)
        for node in (parse_mission_node, analyze_scene_node, select_targets_node, plan_route_node, check_safety_node):
            state = node(state)
        while _route_after_safety(state) == "replan":
            state = check_safety_node(replan_route_node(state))
        return generate_report_node(state)


def build_workflow():
    try:
        from langgraph.graph import END, StateGraph
        graph = StateGraph(MissionState)
        for name, node in (("parse", parse_mission_node), ("vision", analyze_scene_node), ("select", select_targets_node), ("plan", plan_route_node),
                           ("safety", check_safety_node), ("replan", replan_route_node), ("report", generate_report_node)):
            graph.add_node(name, node)
        graph.set_entry_point("parse")
        graph.add_edge("parse", "vision"); graph.add_edge("vision", "select"); graph.add_edge("select", "plan"); graph.add_edge("plan", "safety")
        graph.add_conditional_edges("safety", _route_after_safety, {"replan": "replan", "report": "report"})
        graph.add_edge("replan", "safety"); graph.add_edge("report", END)
        return graph.compile()
    except (ImportError, TypeError, AttributeError):
        return FallbackWorkflow()


workflow = build_workflow()


def run_mission(user_input: str, scene_image_path=None, flight_params=None):
    return workflow.invoke({"user_input": user_input, "scene_image_path": scene_image_path,
                            "flight_params": flight_params or {}, "tool_logs": [], "llm_trace": [], "replan_count": 0})
