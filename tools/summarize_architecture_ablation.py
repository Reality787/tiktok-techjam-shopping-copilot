"""Consolidate C-G experiment outputs into a reproducible decision dataset."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def comparison_row(
    metric: str,
    unit: str,
    v59: float,
    no_dense: float,
    lower_is_better: bool = False,
) -> dict[str, Any]:
    delta = no_dense - v59
    relative = delta / v59 if v59 else None
    return {
        "metric": metric,
        "unit": unit,
        "v59": round(v59, 6),
        "no_dense": round(no_dense, 6),
        "delta_no_dense_minus_v59": round(delta, 6),
        "relative_delta": round(relative, 6) if relative is not None else None,
        "preferred": (
            "no_dense"
            if (lower_is_better and no_dense < v59)
            or (not lower_is_better and no_dense > v59)
            else "v59"
            if no_dense != v59
            else "tie"
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize V5.9 no-dense ablation")
    parser.add_argument("--comparison", type=Path, required=True)
    parser.add_argument("--v59-benchmark", type=Path, required=True)
    parser.add_argument("--no-dense-benchmark", type=Path, required=True)
    parser.add_argument("--v59-exact", type=Path, required=True)
    parser.add_argument("--no-dense-exact", type=Path, required=True)
    parser.add_argument("--asset-manifest", type=Path, required=True)
    parser.add_argument("--offline-smoke", type=Path, required=True)
    parser.add_argument("--offline-results", type=Path, required=True)
    parser.add_argument("--baseline-results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    comparison = load(args.comparison)
    v59_benchmark = load(args.v59_benchmark)
    no_dense_benchmark = load(args.no_dense_benchmark)
    v59_exact = load(args.v59_exact)
    no_dense_exact = load(args.no_dense_exact)
    manifest = load(args.asset_manifest)
    offline_smoke = load(args.offline_smoke)
    offline_results = load(args.offline_results)
    baseline_results = load(args.baseline_results)

    v59_metrics = v59_benchmark["evaluation_metrics"]
    no_dense_metrics = no_dense_benchmark["evaluation_metrics"]
    rows = [
        comparison_row(
            "TechnicalScore",
            "score",
            v59_metrics["recommended_technical_score"],
            no_dense_metrics["recommended_technical_score"],
        ),
        comparison_row(
            "HitRate@10",
            "rate",
            v59_metrics["hit_rate_at_10"],
            no_dense_metrics["hit_rate_at_10"],
        ),
        comparison_row("MRR", "score", v59_metrics["mrr"], no_dense_metrics["mrr"]),
        comparison_row(
            "MTTC",
            "turns",
            v59_metrics["mttc"],
            no_dense_metrics["mttc"],
            lower_is_better=True,
        ),
        comparison_row(
            "Startup (import + Agent init)",
            "seconds",
            v59_benchmark["timing_seconds"]["import_plus_initialization"],
            no_dense_benchmark["timing_seconds"]["import_plus_initialization"],
            lower_is_better=True,
        ),
        comparison_row(
            "First respond",
            "milliseconds",
            v59_benchmark["respond_latency_ms"]["first"],
            no_dense_benchmark["respond_latency_ms"]["first"],
            lower_is_better=True,
        ),
        comparison_row(
            "Mean respond",
            "milliseconds",
            v59_benchmark["respond_latency_ms"]["mean"],
            no_dense_benchmark["respond_latency_ms"]["mean"],
            lower_is_better=True,
        ),
        comparison_row(
            "P50 respond",
            "milliseconds",
            v59_benchmark["respond_latency_ms"]["p50"],
            no_dense_benchmark["respond_latency_ms"]["p50"],
            lower_is_better=True,
        ),
        comparison_row(
            "P95 respond",
            "milliseconds",
            v59_benchmark["respond_latency_ms"]["p95"],
            no_dense_benchmark["respond_latency_ms"]["p95"],
            lower_is_better=True,
        ),
        comparison_row(
            "Official evaluator runtime",
            "seconds",
            v59_exact["wall_time_seconds"],
            no_dense_exact["wall_time_seconds"],
            lower_is_better=True,
        ),
        comparison_row(
            "Peak working set",
            "MiB",
            v59_exact["peak_working_set_mib"],
            no_dense_exact["peak_working_set_mib"],
            lower_is_better=True,
        ),
        comparison_row(
            "Incremental dense assets",
            "bytes",
            int(manifest["total_asset_bytes"]),
            0,
            lower_is_better=True,
        ),
    ]

    exact_offline_match = offline_results == baseline_results
    score_loss = -comparison["overall_metrics"]["recommended_technical_score"][
        "delta_variant_minus_baseline"
    ]
    if score_loss <= 0.01:
        decision_band = "strongly_consider_lightweight"
    elif score_loss <= 0.02:
        decision_band = "deployment_tradeoff"
    else:
        decision_band = "prefer_blair"

    payload = {
        "comparison_rows": rows,
        "score_loss_v59_minus_no_dense": round(score_loss, 6),
        "decision_band": decision_band,
        "scenario_metrics": comparison["scenario_metrics"],
        "session_comparison": comparison["session_comparison"],
        "cpu_validation": {
            "v59": v59_benchmark["cpu_only_controls"],
            "no_dense": no_dense_benchmark["cpu_only_controls"],
        },
        "offline_bundle": {
            "fresh_process_smoke_success": offline_smoke["success"],
            "exact_evaluator_output_match": exact_offline_match,
            "total_asset_bytes": int(manifest["total_asset_bytes"]),
            "total_asset_decimal_mb": round(int(manifest["total_asset_bytes"]) / 1e6, 3),
            "total_asset_mib": round(int(manifest["total_asset_bytes"]) / 1048576, 3),
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
