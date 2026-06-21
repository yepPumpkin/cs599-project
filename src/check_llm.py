"""Verify real provider connectivity without exposing the API key."""

import argparse
import json
from pathlib import Path

from src.tools.llm_adapter import (analyze_mission_with_llm,
                                   analyze_scene_with_llm, get_llm_status,
                                   safe_error)


def main():
    parser = argparse.ArgumentParser(description="Check SkyPatrol real LLM/VLM connectivity")
    parser.add_argument("--vision", action="store_true", help="also analyze the bundled scene image")
    args = parser.parse_args()
    status = get_llm_status()
    print("provider status:", json.dumps(status, ensure_ascii=False))
    if not status["configured"]:
        raise SystemExit("No API key found. Copy .env.example to .env and configure a provider.")
    try:
        plan, trace = analyze_mission_with_llm("检查配电房和变压器，避开建筑物并返航。")
    except Exception as exc:
        raise SystemExit(f"LLM connection failed: {safe_error(exc)}\nReplace the key in .env and retry.")
    print("mission plan:", json.dumps(plan, ensure_ascii=False, indent=2))
    print("mission trace:", json.dumps(trace, ensure_ascii=False, indent=2))
    if args.vision:
        if not status["vision_available"]:
            message = f"vision unavailable: {status.get('vision_reason') or 'no image-capable provider configured'}"
            if status.get("vision_required"):
                raise SystemExit(message)
            print("vision: SKIPPED - " + message)
            return
        scene_path = Path(__file__).resolve().parents[1] / "docs/images/sample_scene.png"
        try:
            scene, vision_trace = analyze_scene_with_llm(str(scene_path), plan["targets"])
        except Exception as exc:
            raise SystemExit(f"Vision connection failed: {safe_error(exc)}\nCheck model access and retry.")
        print("scene analysis:", json.dumps(scene, ensure_ascii=False, indent=2))
        print("vision trace:", json.dumps(vision_trace, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
