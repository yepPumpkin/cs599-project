"""Small deterministic evaluation harness for course demonstrations."""

import json
from pathlib import Path
from statistics import mean

from src.agent.graph import ROOT, run_mission


def evaluate_missions(dataset_path=None):
    dataset_path = Path(dataset_path or ROOT / "src/data/sample_missions.json")
    cases, target_scores, safety_scores, distances = [], [], [], []
    for sample in json.loads(dataset_path.read_text(encoding="utf-8")):
        result = run_mission(sample["input"])
        predicted = result["mission_plan"]["targets"]
        expected = sample["expected_targets"]
        target_accuracy = len(set(predicted) & set(expected)) / max(1, len(set(expected)))
        safety_pass_rate = mean(int(check["passed"]) for check in result["safety_result"]["checks"])
        case = {"name": sample["name"], "target_recall": round(target_accuracy, 3),
                "safety_pass_rate": round(safety_pass_rate, 3), "safe": result["safety_result"]["safe"],
                "distance": result["total_distance"], "replan_count": result["replan_count"],
                "backend": result["planner_backend"]}
        cases.append(case); target_scores.append(target_accuracy); safety_scores.append(safety_pass_rate); distances.append(result["total_distance"])
    return {"case_count": len(cases), "target_recall": round(mean(target_scores), 3),
            "safety_check_pass_rate": round(mean(safety_scores), 3), "average_distance": round(mean(distances), 2),
            "cases": cases}


if __name__ == "__main__":
    print(json.dumps(evaluate_missions(), ensure_ascii=False, indent=2))
