from pathlib import Path

from .vlpa_adapter import (PLANNER_BACKEND, SOURCE_REVISION, astar_avoidance,
                           euclidean, optimize_tsp_route, segment_crosses_polygon)


def _draw_route(route_path, targets, obstacles, output_path, background_path=None):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(12.5, 7.9), facecolor="#0b1114")
    scene_path = Path(background_path) if background_path else Path(__file__).resolve().parents[2] / "docs/images/sample_scene.png"
    if scene_path.exists():
        ax.imshow(plt.imread(scene_path), extent=(0, 680, 0, 430), origin="upper")
    else:
        ax.set_facecolor("#18221c")
    for obstacle in obstacles:
        ax.add_patch(Polygon(obstacle["polygon"], facecolor="#ff3b4f", edgecolor="#ff6575", linewidth=1.5,
                             alpha=.22, label="NFZ-01 / No-fly zone"))
    xs, ys = [p["x"] for p in route_path], [p["y"] for p in route_path]
    ax.plot(xs, ys, color="#06120f", linewidth=6, alpha=.65, zorder=9)
    ax.plot(xs, ys, "-o", color="#46f2c3", markerfacecolor="#0b1519", markeredgecolor="white",
            linewidth=2.2, markersize=5, label="TSP + A* route", zorder=10)
    for target in targets:
        ax.scatter(*target["coord"], s=105, facecolors="none", edgecolors="#ffcf66", linewidth=1.6, zorder=11)
    for index, point in enumerate(route_path):
        ax.annotate(str(index + 1), (point["x"], point["y"]), xytext=(5, -13), textcoords="offset points",
                    color="white", fontsize=7, weight="bold", zorder=12,
                    bbox={"boxstyle": "circle,pad=.2", "facecolor": "#13211e", "edgecolor": "#46f2c3"})
    ax.text(18, 405, "MISSION ROUTE OVERLAY  |  UAV-VLPA COMPATIBLE", color="white", fontsize=8,
            bbox={"facecolor": "#08100f", "edgecolor": "#46f2c3", "alpha": .9, "pad": 5})
    ax.set(xlim=(0, 680), ylim=(0, 430)); ax.axis("off"); ax.legend(loc="upper right", framealpha=.88)
    fig.tight_layout(pad=0); fig.savefig(output_path, dpi=150, bbox_inches="tight", pad_inches=0); plt.close(fig)


def plan_route(selected_targets: list, obstacles: list = None, output_path: str = "docs/images/route_result.png", background_path: str = None) -> dict:
    obstacles = obstacles or []
    tsp = optimize_tsp_route(selected_targets)
    ordered = tsp["route"]
    path, astar_segments, expanded_nodes = [], 0, 0
    for index, target in enumerate(ordered):
        point = tuple(target["coord"])
        if index == 0:
            path.append({"x": point[0], "y": point[1], "type": "target", "id": target["id"]})
            continue
        previous = tuple(ordered[index - 1]["coord"])
        segment = astar_avoidance(previous, point, obstacles)
        if not segment.get("path"):
            raise ValueError(segment.get("error", "A* route planning failed"))
        astar_segments += int(segment["used_astar"]); expanded_nodes += int(segment["expanded_nodes"])
        for x, y in segment["path"][1:-1]:
            path.append({"x": x, "y": y, "type": "astar_detour"})
        path.append({"x": point[0], "y": point[1], "type": "target", "id": target["id"]})
    total = sum(euclidean((a["x"], a["y"]), (b["x"], b["y"])) for a, b in zip(path, path[1:]))
    metrics = {"seed_distance": tsp["seed_distance"], "tsp_distance": tsp["optimized_distance"],
               "final_distance": round(total, 2), "two_opt_passes": tsp["two_opt_passes"],
               "astar_segments": astar_segments, "astar_expanded_nodes": expanded_nodes,
               "detour_waypoints": sum(p["type"] == "astar_detour" for p in path)}
    _draw_route(path, ordered, obstacles, output_path, background_path)
    return {"route_order": [p["id"] for p in ordered], "route_points": ordered, "route_path": path,
            "total_distance": round(total, 2), "output_image_path": output_path,
            "planner_backend": PLANNER_BACKEND, "route_metrics": metrics,
            "source_trace": {"repository": "Sautenich/UAV-VLPA", "revision": SOURCE_REVISION, "license": "MIT"},
            "tool_log": {"agent": "Route Tool", "action": "uav_vlpa_tsp_astar", "status": "success",
                         "message": f"UAV-VLPA 兼容规划完成：2-opt {tsp['two_opt_passes']} 轮，A* 绕障 {astar_segments} 段，总长 {total:.1f}"}}
