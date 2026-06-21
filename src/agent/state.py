from typing import Any, Dict, List, Optional, TypedDict


class MissionState(TypedDict, total=False):
    user_input: str
    scene_image_path: Optional[str]
    flight_params: Dict[str, Any]
    execution_mode: str
    llm_trace: List[Dict[str, Any]]
    scene_analysis: Dict[str, Any]
    mission_plan: Dict[str, Any]
    selected_targets: List[Dict[str, Any]]
    obstacles: List[Dict[str, Any]]
    route_order: List[str]
    route_points: List[Dict[str, Any]]
    route_path: List[Dict[str, Any]]
    total_distance: float
    planner_backend: str
    route_metrics: Dict[str, Any]
    source_trace: Dict[str, Any]
    safety_result: Dict[str, Any]
    need_replan: bool
    replan_count: int
    tool_logs: List[Dict[str, Any]]
    final_report: str
    output_image_path: Optional[str]
