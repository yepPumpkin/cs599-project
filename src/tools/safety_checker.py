import json
import math
from pathlib import Path
from .route_planner import segment_crosses_polygon


def _point_segment_distance(point, start, end):
    dx, dy = end[0] - start[0], end[1] - start[1]
    if dx == dy == 0:
        return math.hypot(point[0] - start[0], point[1] - start[1])
    ratio = max(0.0, min(1.0, ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / (dx * dx + dy * dy)))
    projection = (start[0] + ratio * dx, start[1] + ratio * dy)
    return math.hypot(point[0] - projection[0], point[1] - projection[1])


def _segment_distance(a, b, c, d):
    return min(_point_segment_distance(a, c, d), _point_segment_distance(b, c, d),
               _point_segment_distance(c, a, b), _point_segment_distance(d, a, b))


def _minimum_clearance(route, obstacles):
    distances = []
    for a, b in zip(route, route[1:]):
        segment_a, segment_b = (a["x"], a["y"]), (b["x"], b["y"])
        for obstacle in obstacles:
            polygon = obstacle["polygon"]
            if segment_crosses_polygon(segment_a, segment_b, polygon):
                return 0.0
            for index, edge_start in enumerate(polygon):
                distances.append(_segment_distance(segment_a, segment_b, tuple(edge_start), tuple(polygon[(index + 1) % len(polygon)])))
    return min(distances, default=float("inf"))


def check_safety(route_result: dict, safety_rules_path: str, obstacles: list) -> dict:
    rules = json.loads(Path(safety_rules_path).read_text(encoding="utf-8"))
    route = route_result.get("route_path", [])
    order = route_result.get("route_order", [])
    distance = route_result.get("total_distance", 0)
    crosses = any(segment_crosses_polygon((a["x"], a["y"]), (b["x"], b["y"]), o["polygon"])
                  for a, b in zip(route, route[1:]) for o in obstacles)
    returned = len(order) > 1 and order[-1] == "start"
    clearance = _minimum_clearance(route, obstacles)
    min_clearance = rules.get("min_obstacle_distance", 0)
    approval_required = distance > rules.get("manual_approval_distance", float("inf"))
    checks = [
        {"name": "航点数量检查", "passed": len(route) <= rules["max_waypoints"], "detail": f"{len(route)} <= {rules['max_waypoints']}"},
        {"name": "最大航程检查", "passed": distance <= rules["max_total_distance"], "detail": f"{distance:.1f} <= {rules['max_total_distance']}"},
        {"name": "返航检查", "passed": returned if rules.get("must_return_home") else True, "detail": "路径已返回起点" if returned else "路径未返回起点"},
        {"name": "禁飞区检查", "passed": not crosses, "detail": "未穿越禁飞区" if not crosses else "航段穿越禁飞区"},
        {"name": "障碍物净空检查", "passed": clearance + 1e-9 >= min_clearance,
         "detail": f"最小净空 {clearance:.1f} >= {min_clearance}"},
        {"name": "人工审批阈值", "passed": not approval_required,
         "detail": f"{distance:.1f} {'>' if approval_required else '<='} {rules.get('manual_approval_distance')}（非阻断项）", "advisory": True},
    ]
    warnings = []
    if approval_required:
        warnings.append("航程超过人工审批阈值，执行前需人工确认")
    safe = all(item["passed"] for item in checks if not item.get("advisory"))
    return {"safe": safe, "need_replan": not safe, "risk_level": "low" if safe and not warnings else ("medium" if safe else "high"),
            "checks": checks, "warnings": warnings, "requires_manual_approval": approval_required,
            "minimum_obstacle_clearance": round(clearance, 2) if math.isfinite(clearance) else None,
            "tool_log": {"agent": "Safety Agent", "action": "check_safety", "status": "success", "message": "安全校验通过" if safe else "安全校验未通过"}}
