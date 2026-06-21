import json
from pathlib import Path


def select_targets(mission_plan: dict, patrol_points_path: str) -> dict:
    data = json.loads(Path(patrol_points_path).read_text(encoding="utf-8"))
    points = data["points"]
    selected = [dict(id="start", **points["start"])]
    warnings = []
    for target_id in mission_plan.get("targets", []):
        if target_id in points and target_id != "start":
            selected.append(dict(id=target_id, **points[target_id]))
        else:
            warnings.append(f"未找到巡检目标：{target_id}")
    if mission_plan.get("must_return_home", False):
        selected.append(dict(id="start", **points["start"]))
    return {
        "selected_targets": selected,
        "obstacles": data.get("obstacles", []),
        "warnings": warnings,
        "tool_log": {"agent": "Target Tool", "action": "select_targets", "status": "success", "message": f"已选择 {max(0, len(selected) - 1 - int(mission_plan.get('must_return_home', False)))} 个巡检目标点"},
    }
