"""Compute rank diagnostics from an official TechJam evaluator result file.

This tool is deliberately independent of the Agent and evaluator. It only reads
the evaluator's JSON output and never reads the public dataset or catalog.
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


RANK_BINS = ("rank_1", "rank_2", "rank_3", "rank_4_5", "rank_6_10", "miss")


def rank_bin(rank: int | None) -> str:
    if rank is None:
        return "miss"
    if rank == 1:
        return "rank_1"
    if rank == 2:
        return "rank_2"
    if rank == 3:
        return "rank_3"
    if rank <= 5:
        return "rank_4_5"
    if rank <= 10:
        return "rank_6_10"
    raise ValueError(f"Unexpected successful rank outside Top 10: {rank}")


def summarize(sessions: list[dict[str, Any]]) -> dict[str, Any]:
    ranks = [item.get("best_rank") for item in sessions]
    hit_ranks = [int(rank) for rank in ranks if rank is not None]
    counts = Counter(rank_bin(rank) for rank in ranks)
    sample_count = len(sessions)
    loss_by_bin = Counter()
    for rank in ranks:
        bucket = rank_bin(rank)
        loss_by_bin[bucket] += 1.0 if rank is None else 1.0 - 1.0 / int(rank)
    total_loss = sum(loss_by_bin.values())
    return {
        "sample_count": sample_count,
        "rank_distribution": {name: counts[name] for name in RANK_BINS},
        "rank_distribution_pct": {
            name: round(counts[name] / sample_count, 6) if sample_count else 0.0
            for name in RANK_BINS
        },
        "top1_accuracy": round(counts["rank_1"] / sample_count, 6) if sample_count else 0.0,
        "top3_accuracy": (
            round(sum(rank <= 3 for rank in hit_ranks) / sample_count, 6)
            if sample_count
            else 0.0
        ),
        "median_rank_among_hits": statistics.median(hit_ranks) if hit_ranks else None,
        "mean_rank_among_hits": (
            round(statistics.fmean(hit_ranks), 6) if hit_ranks else None
        ),
        "mrr_loss_from_perfect_top1": {
            "total": round(total_loss / sample_count, 6) if sample_count else 0.0,
            "by_rank_bin": {
                name: round(loss_by_bin[name] / sample_count, 6)
                if sample_count
                else 0.0
                for name in RANK_BINS
            },
            "share_by_rank_bin": {
                name: round(loss_by_bin[name] / total_loss, 6) if total_loss else 0.0
                for name in RANK_BINS
            },
        },
    }


def analyze(payload: dict[str, Any]) -> dict[str, Any]:
    sessions = payload.get("sessions")
    if not isinstance(sessions, list):
        raise ValueError("Input does not contain an official 'sessions' list")

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in sessions:
        if not isinstance(item, dict):
            raise ValueError("Every session must be a JSON object")
        scenario = item.get("scenario_type")
        if not isinstance(scenario, str):
            raise ValueError("Every session must contain scenario_type")
        grouped[scenario].append(item)

    return {
        "source_metrics": {
            key: payload.get(key)
            for key in (
                "sample_count",
                "hit_rate_at_10",
                "mrr",
                "mttc",
                "efficiency",
                "recommended_technical_score",
            )
        },
        "overall": summarize(sessions),
        "by_scenario": {
            scenario: summarize(grouped[scenario]) for scenario in sorted(grouped)
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Analyze Top-10 rank distribution in official evaluator results"
    )
    parser.add_argument("results", type=Path, help="Path to results.json")
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional JSON output path; stdout is always populated",
    )
    args = parser.parse_args()

    payload = json.loads(args.results.read_text(encoding="utf-8"))
    analysis = analyze(payload)
    rendered = json.dumps(analysis, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
