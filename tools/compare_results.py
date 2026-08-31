"""Compare two official TechJam evaluator result files at session level."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


METRICS = (
    "hit_rate_at_10",
    "mrr",
    "mttc",
    "efficiency",
    "recommended_technical_score",
)

COMPARISON_LABELS = (
    "hit_lost",
    "hit_gained",
    "both_miss",
    "ranking_improved",
    "ranking_worsened",
    "ranking_unchanged",
    "hit_turn_earlier",
    "hit_turn_later",
    "hit_turn_unchanged",
)


def complete_counts(counts: Counter[str]) -> dict[str, int]:
    """Render every requested comparison class, including zero counts."""
    return {label: int(counts[label]) for label in COMPARISON_LABELS}


def metric_block(baseline: dict[str, Any], variant: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for metric in METRICS:
        if metric not in baseline or metric not in variant:
            continue
        base_value = float(baseline[metric])
        variant_value = float(variant[metric])
        result[metric] = {
            "baseline": base_value,
            "variant": variant_value,
            "delta_variant_minus_baseline": round(variant_value - base_value, 6),
        }
    return result


def classify_pair(base: dict[str, Any], variant: dict[str, Any]) -> list[str]:
    labels: list[str] = []
    base_hit = bool(base["hit"])
    variant_hit = bool(variant["hit"])
    if base_hit and not variant_hit:
        labels.append("hit_lost")
    elif not base_hit and variant_hit:
        labels.append("hit_gained")
    elif base_hit and variant_hit:
        base_rank = int(base["best_rank"])
        variant_rank = int(variant["best_rank"])
        if variant_rank < base_rank:
            labels.append("ranking_improved")
        elif variant_rank > base_rank:
            labels.append("ranking_worsened")
        else:
            labels.append("ranking_unchanged")

        base_turn = int(base["first_hit_turn"])
        variant_turn = int(variant["first_hit_turn"])
        if variant_turn < base_turn:
            labels.append("hit_turn_earlier")
        elif variant_turn > base_turn:
            labels.append("hit_turn_later")
        else:
            labels.append("hit_turn_unchanged")
    else:
        labels.append("both_miss")
    return labels


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare official evaluator results")
    parser.add_argument("baseline", type=Path)
    parser.add_argument("variant", type=Path)
    parser.add_argument("--baseline-name", default="baseline")
    parser.add_argument("--variant-name", default="variant")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    variant = json.loads(args.variant.read_text(encoding="utf-8"))
    baseline_sessions = {item["sample_id"]: item for item in baseline["sessions"]}
    variant_sessions = {item["sample_id"]: item for item in variant["sessions"]}
    if baseline_sessions.keys() != variant_sessions.keys():
        raise ValueError("Result files contain different sample_id sets")

    overall = Counter()
    by_scenario: dict[str, Counter[str]] = defaultdict(Counter)
    session_changes: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for sample_id in sorted(baseline_sessions):
        base = baseline_sessions[sample_id]
        candidate = variant_sessions[sample_id]
        if base["scenario_type"] != candidate["scenario_type"]:
            raise ValueError(f"Scenario mismatch for {sample_id}")
        scenario = str(base["scenario_type"])
        labels = classify_pair(base, candidate)
        for label in labels:
            overall[label] += 1
            by_scenario[scenario][label] += 1
            if label not in {"ranking_unchanged", "hit_turn_unchanged", "both_miss"}:
                session_changes[label].append(
                    {
                        "sample_id": sample_id,
                        "scenario": scenario,
                        "baseline_rank": base["best_rank"],
                        "variant_rank": candidate["best_rank"],
                        "baseline_turn": base["first_hit_turn"],
                        "variant_turn": candidate["first_hit_turn"],
                    }
                )

    scenario_metrics: dict[str, Any] = {}
    for scenario in sorted(baseline["scenario_metrics"]):
        base_metrics = baseline["scenario_metrics"][scenario]
        variant_metrics = variant["scenario_metrics"][scenario]
        scenario_metrics[scenario] = metric_block(base_metrics, variant_metrics)

    payload = {
        "baseline_name": args.baseline_name,
        "variant_name": args.variant_name,
        "sample_count": len(baseline_sessions),
        "overall_metrics": metric_block(baseline, variant),
        "scenario_metrics": scenario_metrics,
        "session_comparison": {
            "overall": complete_counts(overall),
            "by_scenario": {
                scenario: complete_counts(counts)
                for scenario, counts in sorted(by_scenario.items())
            },
            "changed_sessions": dict(sorted(session_changes.items())),
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
