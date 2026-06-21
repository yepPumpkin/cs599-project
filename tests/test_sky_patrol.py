from pathlib import Path

import src.agent.graph as graph_module
from src.agent.graph import (POINTS_PATH, RULES_PATH, analyze_scene_node,
                             parse_mission, parse_mission_node, run_mission,
                             select_targets_node)
from src.tools.route_planner import plan_route
from src.tools.safety_checker import check_safety
from src.tools.target_selector import select_targets
from src.tools.vlpa_adapter import astar_avoidance, optimize_tsp_route, segment_crosses_polygon
from src.evaluation import evaluate_missions


MISSION = "请巡检配电房、变压器和光伏板区域，避开建筑物，最后返回起点。"


def test_parse_mission_recognizes_targets():
    result = parse_mission(MISSION)
    assert result["targets"] == ["power_room", "transformer", "solar_panel"]
    assert result["must_return_home"] is True


def test_target_selection_returns_coordinates():
    selected = select_targets(parse_mission(MISSION), str(POINTS_PATH))["selected_targets"]
    assert selected[0]["coord"] == [50, 50]
    assert selected[-1]["id"] == "start"


def test_route_and_safety(tmp_path):
    selection = select_targets(parse_mission(MISSION), str(POINTS_PATH))
    route = plan_route(selection["selected_targets"], selection["obstacles"], str(tmp_path / "route.png"))
    assert route["route_path"] and (tmp_path / "route.png").exists()
    safety = check_safety(route, str(RULES_PATH), selection["obstacles"])
    assert safety["checks"] and safety["safe"]


def test_complete_workflow_generates_report():
    result = run_mission(MISSION)
    assert "无人机巡检任务规划报告" in result["final_report"]
    assert result["tool_logs"]
    assert Path(result["output_image_path"]).exists()
    assert result["source_trace"]["repository"] == "Sautenich/UAV-VLPA"
    assert "TSP(2-opt)" in result["planner_backend"]


def test_uav_vlpa_tsp_local_search_never_worsens_seed():
    points = [
        {"id": "start", "coord": [0, 0]},
        {"id": "a", "coord": [9, 1]},
        {"id": "b", "coord": [2, 8]},
        {"id": "c", "coord": [8, 9]},
        {"id": "start", "coord": [0, 0]},
    ]
    result = optimize_tsp_route(points)
    assert result["optimized_distance"] <= result["seed_distance"]
    assert result["route"][0]["id"] == result["route"][-1]["id"] == "start"


def test_uav_vlpa_astar_avoids_polygon():
    obstacle = {"polygon": [[4, -2], [6, -2], [6, 2], [4, 2]]}
    result = astar_avoidance((0, 0), (10, 0), [obstacle], margin=1)
    assert result["used_astar"] and len(result["path"]) > 2
    assert all(not segment_crosses_polygon(a, b, obstacle["polygon"]) for a, b in zip(result["path"], result["path"][1:]))


def test_evaluation_covers_sample_dataset():
    result = evaluate_missions()
    assert result["case_count"] == 3
    assert result["target_recall"] == 1.0


def test_real_llm_contract_switches_execution_mode(monkeypatch):
    def fake_llm(_text):
        return ({"mission_type": "电力巡检", "targets": ["transformer"], "constraints": ["夜间复核"],
                 "must_return_home": True, "avoid_obstacles": True, "need_safety_check": True,
                 "need_report": True, "rationale": "模型识别到变压器", "parser": "llm_structured_output"},
                {"provider": "openai", "model": "test-vision-model", "request_id": "resp_test_123",
                 "latency_ms": 88, "usage": {"total_tokens": 42}, "fallback": False})
    monkeypatch.setattr(graph_module, "analyze_mission_with_llm", fake_llm)
    state = parse_mission_node({"user_input": "检查设备", "tool_logs": [], "llm_trace": []})
    assert state["execution_mode"] == "LIVE_LLM"
    assert state["mission_plan"]["targets"] == ["transformer"]
    assert state["llm_trace"][0]["request_id"] == "resp_test_123"


def test_visual_model_coordinates_drive_target_selection(monkeypatch):
    def fake_vision(_path, _targets):
        return ({"scene_summary": "测试变电站", "detected_targets": [
                    {"id": "transformer", "label": "视觉变压器", "x_norm": 800, "y_norm": 200,
                     "confidence": .96, "evidence": "可见变压器组"}],
                 "obstacles": [{"id": "vlm_building", "label": "视觉建筑", "x1_norm": 300, "y1_norm": 300,
                                 "x2_norm": 500, "y2_norm": 600, "confidence": .9}],
                 "home_x_norm": 100, "home_y_norm": 900, "uncertainty_notes": [],
                 "coordinate_system": "normalized_top_left_1000"},
                {"provider": "openai", "model": "test-vision-model", "request_id": "resp_vision_123",
                 "latency_ms": 120, "usage": {"total_tokens": 90}, "fallback": False})
    monkeypatch.setattr(graph_module, "analyze_scene_with_llm", fake_vision)
    state = {"mission_plan": {"targets": ["transformer"], "must_return_home": True},
             "scene_image_path": "dummy.png", "execution_mode": "LIVE_LLM", "tool_logs": [], "llm_trace": []}
    state = analyze_scene_node(state)
    state = select_targets_node(state)
    assert state["execution_mode"] == "LIVE_MULTIMODAL"
    assert state["selected_targets"][1]["coord"] == [544, 344]
    assert state["selected_targets"][1]["source"] == "vlm"
    assert state["obstacles"][0]["id"] == "vlm_building"
