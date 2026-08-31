"""Reproduce and trace every miss from an official TechJam result file.

The script discovers misses from results.json (no sample IDs or target ASINs are
hard-coded), replays the official deterministic simulator, and instruments the
unchanged Agent through a subclass. It does not alter evaluator scoring.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from evaluator.local_evaluator import (  # noqa: E402
    MAX_TURNS,
    TOP_K,
    catalog_index,
    coarse_category,
    customer_reply,
    initial_message,
    load_jsonl,
    materialize_hidden_fields,
    normalize_recommendations,
)
import starter.agent as agent_module  # noqa: E402
from starter.agent import Agent  # noqa: E402


# Progress bars obscure the compact trace output but do not affect inference.
agent_module.tqdm = lambda iterable, **_: iterable


def item_rank(items: list[str], target: str) -> int | None:
    return items.index(target) + 1 if target in items else None


class TracingAgent(Agent):
    """Unchanged V5.9 behavior with read-only per-stage observations."""

    def begin_turn(self, target: str) -> None:
        self.trace_target = target
        self.turn_trace: dict[str, Any] = {
            "bm25_rank": None,
            "blair_rank": None,
            "target_in_initial_candidate_pool": False,
            "fusion_rank": None,
            "fusion_full_rank": None,
            "rerank_pre_rank": None,
            "rerank_post_rank": None,
        }

    def _choose_weights(
        self, conversation_text: str, user_message: str
    ) -> tuple[float, float]:
        weights = super()._choose_weights(conversation_text, user_message)
        if hasattr(self, "turn_trace"):
            self.turn_trace["conversation_text"] = conversation_text
            self.turn_trace["bm25_weight"] = weights[0]
            self.turn_trace["blair_weight"] = weights[1]
        return weights

    def _bm25_search(self, conversation_text: str, candidate_count: int) -> list[str]:
        # A larger LIMIT preserves SQLite FTS5 ordering, allowing the exact
        # catalog-wide lexical rank to be observed without changing the Top 100.
        full = super()._bm25_search(conversation_text, len(self.product_asins))
        actual = full[:candidate_count]
        self.turn_trace["bm25_rank"] = item_rank(full, self.trace_target)
        self.turn_trace["bm25_top100_rank"] = item_rank(actual, self.trace_target)
        self.turn_trace["bm25_candidate_count"] = len(actual)
        return actual

    def _dense_search(self, conversation_text: str, candidate_count: int) -> list[str]:
        # This is the V5.9 implementation with the full target rank retained.
        query_embedding = self._encode([conversation_text], batch_size=1)[0]
        scores = self.product_embeddings @ query_embedding
        candidate_count = min(candidate_count, len(scores))
        indices = np.argpartition(scores, -candidate_count)[-candidate_count:]
        indices = indices[np.argsort(scores[indices])[::-1]]
        actual = [self.product_asins[int(index)] for index in indices]

        target_index = self.product_asins.index(self.trace_target)
        target_score = scores[target_index]
        self.turn_trace["blair_rank"] = int(np.count_nonzero(scores > target_score)) + 1
        self.turn_trace["blair_top100_rank"] = item_rank(actual, self.trace_target)
        self.turn_trace["blair_candidate_count"] = len(actual)
        self.turn_trace["target_in_initial_candidate_pool"] = bool(
            self.turn_trace["bm25_top100_rank"] is not None
            or self.turn_trace["blair_top100_rank"] is not None
        )
        return actual

    def _rrf_fusion(
        self,
        bm25_results: list[str],
        dense_results: list[str],
        top_k: int,
        bm25_weight: float,
        dense_weight: float,
    ) -> list[str]:
        actual = super()._rrf_fusion(
            bm25_results, dense_results, top_k, bm25_weight, dense_weight
        )
        full = super()._rrf_fusion(
            bm25_results,
            dense_results,
            len(set(bm25_results) | set(dense_results)),
            bm25_weight,
            dense_weight,
        )
        self.turn_trace["fusion_requested_count"] = top_k
        self.turn_trace["fusion_rank"] = item_rank(actual, self.trace_target)
        self.turn_trace["fusion_full_rank"] = item_rank(full, self.trace_target)
        return actual

    def _popularity_rerank(self, asins: list[str]) -> list[str]:
        self.turn_trace["rerank_pre_rank"] = item_rank(asins, self.trace_target)
        reranked = super()._popularity_rerank(asins)
        self.turn_trace["rerank_post_rank"] = item_rank(reranked, self.trace_target)
        return reranked


def query_stage_ranks(
    agent: TracingAgent,
    target: str,
    query: str,
    current_message: str,
) -> dict[str, Any]:
    """Evaluate one counterfactual query without mutating session state."""

    bm25 = Agent._bm25_search(agent, query, len(agent.product_asins))
    bm25_top = bm25[: agent_module.BM25_CANDIDATES]
    embedding = Agent._encode(agent, [query], batch_size=1)[0]
    scores = agent.product_embeddings @ embedding
    dense_count = min(agent_module.DENSE_CANDIDATES, len(scores))
    indices = np.argpartition(scores, -dense_count)[-dense_count:]
    indices = indices[np.argsort(scores[indices])[::-1]]
    dense_top = [agent.product_asins[int(index)] for index in indices]
    target_index = agent.product_asins.index(target)
    dense_rank = int(np.count_nonzero(scores > scores[target_index])) + 1
    bm25_weight, dense_weight = Agent._choose_weights(agent, query, current_message)
    fused = Agent._rrf_fusion(
        agent,
        bm25_top,
        dense_top,
        len(set(bm25_top) | set(dense_top)),
        bm25_weight,
        dense_weight,
    )
    return {
        "query": query,
        "bm25_rank": item_rank(bm25, target),
        "bm25_top100_rank": item_rank(bm25_top, target),
        "blair_rank": dense_rank,
        "blair_top100_rank": item_rank(dense_top, target),
        "target_in_initial_candidate_pool": target in set(bm25_top) | set(dense_top),
        "fusion_full_rank": item_rank(fused, target),
        "bm25_weight": bm25_weight,
        "blair_weight": dense_weight,
    }


def replay_miss(
    agent: TracingAgent,
    sample: dict[str, Any],
    catalog_ids: set[str],
    categories: dict[str, list[str]],
    products: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    sample_id = str(sample["sample_id"])
    session_id = f"trace_{sample_id}"
    target = str(sample["ground_truth"]["parent_asin"])
    agent.reset(session_id, sample["user_profile"])
    intent_card, behavior = materialize_hidden_fields(sample, products)
    effective = {**sample, "intent_card": intent_card, "behavior": behavior}
    category = coarse_category(categories.get(target, []))
    disclosed: set[str] = set()
    boundary_used = False
    override_applied = sample["scenario_type"] != "intent_override"
    user_message = initial_message(effective, category, disclosed)
    turns: list[dict[str, Any]] = []

    for turn in range(1, MAX_TURNS + 1):
        eligible = override_applied
        history_before = list(agent._history[session_id])
        shown_before = sorted(agent._shown_asins[session_id])
        agent.begin_turn(target)
        response = agent.respond(session_id, user_message, turn, TOP_K)
        recommendations = normalize_recommendations(
            response.get("recommendations"), catalog_ids
        )
        turns.append(
            {
                "turn": turn,
                "eligible_for_hit": eligible,
                "user_message": user_message,
                "conversation_state": {
                    "history_before": history_before,
                    "history_after": list(agent._history[session_id]),
                    "shown_asins_before": shown_before,
                    "shown_asins_after": sorted(agent._shown_asins[session_id]),
                    "override_detected": bool(agent_module.OVERRIDE_RE.search(user_message)),
                    "no_information_detected": bool(
                        agent_module.NO_INFORMATION_RE.search(user_message)
                    ),
                    "disclosed_constraints": sorted(disclosed),
                },
                "ask_attribute": response.get("ask_attribute"),
                "recommendations": recommendations,
                "target_recommendation_rank": item_rank(recommendations, target),
                "retrieval": dict(agent.turn_trace),
            }
        )

        if turn == MAX_TURNS:
            break
        override = effective.get("behavior", {}).get("override") or {}
        if not override_applied and turn + 1 == int(override.get("turn", 3)):
            override_applied = True
            new_value = str(override.get("new_value", ""))
            if new_value:
                disclosed.add(new_value)
            user_message = str(
                override.get(
                    "message", "Actually, please ignore my earlier preference."
                )
            )
        else:
            user_message, boundary_used = customer_reply(
                effective,
                response.get("ask_attribute"),
                disclosed,
                boundary_used,
            )

    override_audit: dict[str, Any] | None = None
    override = behavior.get("override") or {}
    if override:
        override_turn = int(override.get("turn", 3))
        traced_override = next(item for item in turns if item["turn"] == override_turn)
        actual_history = " ".join(
            traced_override["conversation_state"]["history_after"]
        )
        old_value = str(override.get("old_value", ""))
        new_value = str(override.get("new_value", ""))
        override_message = str(override.get("message", ""))
        remove_old_only_query = (
            re.sub(re.escape(old_value), "", actual_history, flags=re.IGNORECASE)
            if old_value
            else actual_history
        )
        remove_old_only_query = re.sub(r";\s*\.", ".", remove_old_only_query)
        remove_old_only_query = re.sub(r"\s+", " ", remove_old_only_query).strip()
        new_intent_only_query = f"I'm looking for {category}. {override_message}"
        override_audit = {
            "override_turn": override_turn,
            "old_value": old_value,
            "new_value": new_value,
            "old_intent_removed_from_history": bool(
                not old_value or old_value not in actual_history
            ),
            "new_intent_present_in_history": bool(
                not new_value or new_value in actual_history
            ),
            "actual_post_override": traced_override["retrieval"],
            "counterfactual_remove_old_intent_only": query_stage_ranks(
                agent, target, remove_old_only_query, override_message
            ),
            "counterfactual_category_plus_new_intent_only": query_stage_ranks(
                agent, target, new_intent_only_query, override_message
            ),
        }

    eligible_turns = [item for item in turns if item["eligible_for_hit"]]
    entered_pool = any(
        item["retrieval"]["target_in_initial_candidate_pool"]
        for item in eligible_turns
    )
    if override_audit and not override_audit["old_intent_removed_from_history"]:
        counterfactual_rank = override_audit[
            "counterfactual_remove_old_intent_only"
        ]["fusion_full_rank"]
        if counterfactual_rank is not None and counterfactual_rank <= TOP_K:
            suggested_classification = "State failure"
        elif entered_pool:
            suggested_classification = "Reranking failure"
        else:
            suggested_classification = "Retrieval failure"
    elif entered_pool:
        suggested_classification = "Reranking failure"
    else:
        suggested_classification = "Retrieval failure"

    product = products[target]
    return {
        "sample_id": sample_id,
        "scenario": sample["scenario_type"],
        "target_parent_asin": target,
        "target_title": product.get("title"),
        "target_category": category,
        "intent_card": intent_card,
        "behavior": behavior,
        "turns": turns,
        "override_state_audit": override_audit,
        "suggested_classification": suggested_classification,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Trace every miss in results.json")
    parser.add_argument("--results", type=Path, default=Path("results.json"))
    parser.add_argument("--dataset", type=Path, default=Path("data/public_set.jsonl"))
    parser.add_argument("--catalog", type=Path, default=Path("data/catalog.jsonl"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    os.chdir(PROJECT_ROOT)
    result = json.loads(args.results.read_text(encoding="utf-8"))
    miss_ids = {
        str(item["sample_id"]) for item in result["sessions"] if not item["hit"]
    }
    samples = [
        item for item in load_jsonl(args.dataset) if str(item["sample_id"]) in miss_ids
    ]
    catalog_ids, categories, products = catalog_index(args.catalog)
    agent = TracingAgent(args.catalog)
    traces = [
        replay_miss(agent, sample, catalog_ids, categories, products)
        for sample in samples
    ]
    payload = {
        "source_results": str(args.results.resolve()),
        "miss_count": len(miss_ids),
        "traced_count": len(traces),
        "all_misses_reproduced": all(
            not any(
                turn["eligible_for_hit"]
                and turn["target_recommendation_rank"] is not None
                for turn in trace["turns"]
            )
            for trace in traces
        ),
        "traces": traces,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    summary = {
        "miss_count": payload["miss_count"],
        "traced_count": payload["traced_count"],
        "all_misses_reproduced": payload["all_misses_reproduced"],
        "classifications": {
            trace["sample_id"]: trace["suggested_classification"] for trace in traces
        },
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
