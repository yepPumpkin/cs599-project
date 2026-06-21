"""Lightweight compatibility layer for the UAV-VLPA planning pipeline.

UAV-VLPA combines VLM landmark grounding, TSP local search, and A* planning.
The upstream runtime needs a large Molmo model, GPU, and API access, so this
module preserves its planning contracts with deterministic local algorithms.
See THIRD_PARTY_NOTICES.md for provenance and license information.
"""

from __future__ import annotations

import heapq
import math
import os
from typing import Dict, Iterable, List, Sequence, Tuple

Point = Tuple[float, float]
SOURCE_REPOSITORY = "https://github.com/Sautenich/UAV-VLPA"
SOURCE_REVISION = "8f37a634bd8a17f8d5485031645977cfcf227f18"
PLANNER_BACKEND = "UAV-VLPA-compatible TSP(2-opt) + A* visibility graph"


def euclidean(a: Point, b: Point) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def route_length(points: Sequence[Point]) -> float:
    return sum(euclidean(a, b) for a, b in zip(points, points[1:]))


def _orientation(a: Point, b: Point, c: Point) -> int:
    value = (b[1] - a[1]) * (c[0] - b[0]) - (b[0] - a[0]) * (c[1] - b[1])
    return 0 if abs(value) < 1e-9 else (1 if value > 0 else 2)


def _segments_intersect(a: Point, b: Point, c: Point, d: Point) -> bool:
    return _orientation(a, b, c) != _orientation(a, b, d) and _orientation(c, d, a) != _orientation(c, d, b)


def segment_crosses_polygon(a: Point, b: Point, polygon: Sequence[Sequence[float]]) -> bool:
    vertices = [tuple(p) for p in polygon]
    return any(_segments_intersect(a, b, vertices[i], vertices[(i + 1) % len(vertices)]) for i in range(len(vertices)))


def _nearest_neighbor(points: Sequence[dict], return_home: bool) -> List[dict]:
    if len(points) < 2:
        return list(points)
    route, remaining = [points[0]], list(points[1:-1] if return_home else points[1:])
    while remaining:
        nxt = min(remaining, key=lambda item: euclidean(tuple(route[-1]["coord"]), tuple(item["coord"])))
        route.append(nxt)
        remaining.remove(nxt)
    if return_home:
        route.append(points[-1])
    return route


def optimize_tsp_route(points: Sequence[dict]) -> Dict[str, object]:
    """Optimize target order using UAV-VLPA-style local search.

    The first point and an optional trailing home point stay fixed. A nearest
    neighbor seed is improved with deterministic 2-opt until convergence.
    """
    points = list(points)
    return_home = len(points) > 1 and points[0].get("id") == points[-1].get("id") == "start"
    route = _nearest_neighbor(points, return_home)
    seed_distance = route_length([tuple(p["coord"]) for p in route])
    passes, improved = 0, True
    last_mutable = len(route) - 1 if return_home else len(route)
    while improved:
        improved = False
        passes += 1
        for i in range(1, max(1, last_mutable - 1)):
            for j in range(i + 1, last_mutable):
                candidate = route[:i] + list(reversed(route[i:j + 1])) + route[j + 1:]
                old = route_length([tuple(p["coord"]) for p in route])
                new = route_length([tuple(p["coord"]) for p in candidate])
                if new + 1e-9 < old:
                    route, improved = candidate, True
        if passes > 50:
            break
    optimized_distance = route_length([tuple(p["coord"]) for p in route])
    return {"route": route, "seed_distance": round(seed_distance, 2),
            "optimized_distance": round(optimized_distance, 2), "two_opt_passes": passes}


def _expanded_corners(polygon: Sequence[Sequence[float]], margin: float) -> List[Point]:
    xs, ys = [p[0] for p in polygon], [p[1] for p in polygon]
    return [(min(xs) - margin, min(ys) - margin), (max(xs) + margin, min(ys) - margin),
            (max(xs) + margin, max(ys) + margin), (min(xs) - margin, max(ys) + margin)]


def _same_point(a: Point, b: Point) -> bool:
    return abs(a[0] - b[0]) < 1e-9 and abs(a[1] - b[1]) < 1e-9


def _strictly_inside(point: Point, polygon: Sequence[Sequence[float]]) -> bool:
    inside = False
    x, y = point
    for index, first in enumerate(polygon):
        second = polygon[(index + 1) % len(polygon)]
        if _point_on_segment(point, tuple(first), tuple(second)):
            return False
        if (first[1] > y) != (second[1] > y):
            crossing_x = (second[0] - first[0]) * (y - first[1]) / (second[1] - first[1]) + first[0]
            if x < crossing_x:
                inside = not inside
    return inside


def _point_on_segment(point: Point, a: Point, b: Point) -> bool:
    cross = (point[1] - a[1]) * (b[0] - a[0]) - (point[0] - a[0]) * (b[1] - a[1])
    return abs(cross) < 1e-9 and min(a[0], b[0]) - 1e-9 <= point[0] <= max(a[0], b[0]) + 1e-9 and min(a[1], b[1]) - 1e-9 <= point[1] <= max(a[1], b[1]) + 1e-9


def _visible(a: Point, b: Point, obstacles: Sequence[dict]) -> bool:
    for obstacle in obstacles:
        polygon = [tuple(point) for point in obstacle["polygon"]]
        for index, c in enumerate(polygon):
            d = polygon[(index + 1) % len(polygon)]
            if any(_same_point(endpoint, vertex) for endpoint in (a, b) for vertex in (c, d)):
                continue
            if _segments_intersect(a, b, c, d):
                return False
        midpoint = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        if _strictly_inside(midpoint, polygon):
            return False
    return True


def astar_avoidance(start: Point, goal: Point, obstacles: Sequence[dict], margin: float = 20) -> Dict[str, object]:
    """Find a collision-free segment using A* over an obstacle visibility graph."""
    inflated = [{**obstacle, "polygon": _expanded_corners(obstacle["polygon"], margin)} for obstacle in obstacles]
    if _visible(start, goal, inflated):
        return {"path": [start, goal], "expanded_nodes": 0, "used_astar": False}
    nodes = [start, goal]
    for obstacle in inflated:
        nodes.extend(tuple(point) for point in obstacle["polygon"])
    adjacency: Dict[int, List[Tuple[int, float]]] = {i: [] for i in range(len(nodes))}
    for i in range(len(nodes)):
        for j in range(i + 1, len(nodes)):
            if _visible(nodes[i], nodes[j], inflated):
                weight = euclidean(nodes[i], nodes[j])
                adjacency[i].append((j, weight)); adjacency[j].append((i, weight))
    queue = [(euclidean(start, goal), 0.0, 0)]
    parent, best, expanded = {}, {0: 0.0}, 0
    while queue:
        _, cost, current = heapq.heappop(queue)
        if cost > best.get(current, float("inf")):
            continue
        expanded += 1
        if current == 1:
            order = [1]
            while order[-1] != 0:
                order.append(parent[order[-1]])
            order.reverse()
            return {"path": [nodes[index] for index in order], "expanded_nodes": expanded, "used_astar": True}
        for neighbor, weight in adjacency[current]:
            candidate = cost + weight
            if candidate < best.get(neighbor, float("inf")):
                best[neighbor], parent[neighbor] = candidate, current
                heapq.heappush(queue, (candidate + euclidean(nodes[neighbor], goal), candidate, neighbor))
    return {"path": [], "expanded_nodes": expanded, "used_astar": True, "error": "A* 未找到安全路径"}


def call_original_tsp(points: list):
    result = optimize_tsp_route(points)
    return {"available": True, "result": result, "backend": "uav_vlpa_compatible_2opt",
            "message": "已使用 UAV-VLPA 风格的 TSP 局部搜索适配器"}


def call_original_astar(points: list, obstacles: list):
    if len(points) < 2:
        return {"available": False, "result": None, "message": "A* 至少需要两个点"}
    result = astar_avoidance(tuple(points[0]), tuple(points[-1]), obstacles)
    return {"available": bool(result.get("path")), "result": result, "backend": "uav_vlpa_compatible_astar",
            "message": "已使用 UAV-VLPA 风格的 A* 可见图适配器"}


def call_original_vlm_or_fallback(image_path: str, query: str):
    enabled = os.getenv("ENABLE_UAV_VLPA_VLM", "0") == "1"
    if enabled:
        return {"available": False, "targets": [], "backend": "uav_vlpa_molmo",
                "message": "已请求真实 Molmo 后端，但轻量交付未安装 12GB+ VRAM 模型依赖"}
    return {"available": False, "targets": [], "backend": "annotated_scene_fallback",
            "message": "Molmo VLM 默认关闭，使用预标注电力场景；设置 ENABLE_UAV_VLPA_VLM=1 可显式探测"}
