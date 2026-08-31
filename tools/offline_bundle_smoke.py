"""Fresh-process initialization/respond smoke test for the offline bundle."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))


def main() -> None:
    parser = argparse.ArgumentParser(description="Smoke-test submission.Agent offline")
    parser.add_argument("--catalog", type=Path, default=Path("data/catalog.jsonl"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    import_started = time.perf_counter()
    from submission.agent import Agent

    import_seconds = time.perf_counter() - import_started
    init_started = time.perf_counter()
    agent = Agent(args.catalog)
    initialization_seconds = time.perf_counter() - init_started
    agent.reset("offline_smoke", {})
    respond_started = time.perf_counter()
    response = agent.respond(
        "offline_smoke",
        "I'm looking for women's winter jackets. Polyester matters.",
        1,
        10,
    )
    respond_seconds = time.perf_counter() - respond_started

    recommendations = response.get("recommendations")
    if not isinstance(recommendations, list) or not recommendations:
        raise RuntimeError("Offline Agent returned no recommendations")
    payload = {
        "success": True,
        "offline_environment": {
            key: os.environ.get(key)
            for key in (
                "HF_HUB_OFFLINE",
                "TRANSFORMERS_OFFLINE",
                "HF_HOME",
                "HUGGINGFACE_HUB_CACHE",
                "CUDA_VISIBLE_DEVICES",
            )
        },
        "timing_seconds": {
            "module_import": round(import_seconds, 6),
            "agent_initialization": round(initialization_seconds, 6),
            "first_respond": round(respond_seconds, 6),
        },
        "agent_device": str(agent.device),
        "model_path": str(agent.model.name_or_path),
        "embedding_path": str(agent.embedding_path.resolve()),
        "asin_path": str(agent.asin_path.resolve()),
        "recommendation_count": len(recommendations),
        "first_recommendation": recommendations[0],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
