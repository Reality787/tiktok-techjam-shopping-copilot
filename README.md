# TikTok TechJam 2026 — Shopping Copilot

An offline, lightweight conversational shopping agent for Track 4: AI Conversational Search and Recommendations.

## Problem

Shopping queries are often incomplete. A customer may begin with a broad product category, add constraints over several turns, or change direction entirely. The Agent must use that conversation to rank the exact catalog `parent_asin` within ten recommendations while keeping interaction efficient.

The challenge uses a frozen catalog of 50,000 Clothing, Shoes & Jewelry products. Exact `parent_asin` equality is required for a hit.

## Approach

The final system is a deterministic, CPU-only retrieval Agent. It combines:

- multi-turn conversation memory;
- active clarification while recommending on every turn;
- SQLite FTS5 BM25 retrieval;
- cross-turn recommendation diversification;
- explicit intent-override handling;
- quality-adjusted catalog popularity reranking.

It needs no LLM API, network connection, model download, GPU, or dense embedding file.

## Architecture

```text
User message
    ↓
Conversation memory and override handling
    ↓
BM25 retrieval over the frozen catalog
    ↓
Unseen-candidate selection across turns
    ↓
Quality-adjusted Top-10 reranking
    ↓
Clarification question + ranked parent_asin recommendations
```

The final submission entry point is `submission/agent.py`. `starter/agent.py` is retained only as experiment history and is not the final delivery Agent.

## Conversation State

Each session maintains the accepted user-message history and the set of products already shown. Deterministic no-information replies are excluded from the retrieval query. Previously shown products are suppressed so later turns explore new candidates. On an explicit intent override, the shown-product set is cleared so products relevant to the new request are eligible again.

This is deliberately lightweight conversational memory rather than an LLM-generated slot state. It is fast and reproducible, but contradictory historical words can still remain in the lexical query.

## Adaptive Clarification

The Agent returns recommendations and asks a follow-up question in the same turn. The final policy uses the allowed `other` clarification attribute so the user or official simulator can reveal the next undisclosed preference without forcing an unreliable attribute classifier. Each new answer updates the retrieval query and candidate set.

This clarification policy is effective on the released evaluator, but its broad use of `other` is a known simulator-dependence limitation.

## BM25 Retrieval

At startup, the Agent builds an in-memory SQLite FTS5 index over title, categories, features, details, store, and description. Conversation-policy boilerplate is removed from lexical terms. BM25 retrieves up to 100 candidates, protects the lexical head, and supports deeper unseen pagination after known constraints are exhausted.

## Quality-adjusted Reranking

The already-selected Top 10 is reordered using only participant-visible catalog metadata:

```text
quality_fraction = (clamp(average_rating, 1, 5) - 1) / 4
popularity = log1p(max(0, rating_number) × quality_fraction)
rerank_score(position, asin) = -position + 0.75 × popularity[asin]
```

This stage cannot introduce a new Top-10 member. It improves rank quality without using public targets, target frequency, sample IDs, evaluator output, or session labels.

## Results

Results below are measured on the released **200-session public evaluation set**. They do not claim or imply a private-evaluation score.

| System | HitRate@10 | MRR | MTTC | TechnicalScore |
|---|---:|---:|---:|---:|
| Official BM25 baseline | 0.125 | 0.068034 | 9.810 | 0.106710 |
| Final Lightweight | **0.990** | **0.763982** | **2.710** | **0.889995** |

Final Lightweight efficiency is `0.8290`.

## Official Baseline vs Final Lightweight

Conversation memory produced the largest early improvement. Active clarification then increased recall across vague and browsing sessions. Cross-turn diversification and BM25 pagination improved coverage, while catalog-only quality-adjusted reranking raised MRR. The final lightweight Agent reaches the same public HitRate@10 as the denser V5.9 experiment without requiring a neural retrieval runtime.

## Performance / Deployment Trade-off

Both variants were benchmarked CPU-only on the same Windows/Python 3.11 host over the complete released 200-session evaluator.

| Variant | TechnicalScore | Peak RAM | Evaluator runtime | Dense assets |
|---|---:|---:|---:|---:|
| V5.9 with BLaIR | 0.894579 | ~1,286 MB | ~77.8 s | ~626 MB |
| Final Lightweight | 0.889995 | **~338 MB** | **~32.6 s** | **0 MB** |

The BLaIR version improves public score by only `0.004584` and does not add a public-set hit. The final submission chooses the lightweight Agent because it cuts runtime, RAM, startup cost, package size, and offline-delivery risk while preserving `0.990` HitRate@10.

## How to Install

Python 3.11 is recommended. The final Agent uses only the Python standard library and requires SQLite with FTS5 enabled.

```bash
python -m venv .venv
```

Activate the environment, then run:

```bash
python -m pip install -r submission/requirements.txt
```

The requirements file intentionally installs no third-party packages.

## Catalog Setup

The catalog is not committed to the public repository. Download `catalog.jsonl.gz` from the organizer-provided release, verify its published SHA-256, and extract it as:

```text
data/catalog.jsonl
```

## How to Run

The final evaluator-facing class is:

```python
from submission.agent import Agent
```

It exports:

```python
Agent.reset(session_id, user_profile)
Agent.respond(session_id, user_message, turn, top_k)
```

`respond()` returns the required `message`, `ask_attribute`, ordered `recommendations`, and non-negative `usage` fields.

## How to Reproduce the Evaluator Score

The released evaluator imports `starter.agent` directly. To test the final package without editing either the starter or evaluator, use the provided import bridge:

```bash
python tools/verify_submission.py
```

Run it from the repository root after placing the catalog at `data/catalog.jsonl`. It injects `submission/agent.py` only for that process and then runs the unchanged official evaluator. Expected released-public-set result:

```text
HitRate@10 = 0.990
MRR = 0.763982
MTTC = 2.710
Efficiency = 0.8290
TechnicalScore = 0.889995
```

## How to Run `demo.py`

```bash
python demo.py
```

The three-turn terminal demo calls the real lightweight Agent and enriches its Top-5 recommendations with title and price from the catalog. It is presentation-only and is not used by the evaluator.

## Limitations

- The Agent uses lexical conversation memory rather than learned semantic retrieval.
- A later override clears recommendation history, but old lexical terms may remain in conversation text.
- `ask_attribute="other"` is intentionally broad and may behave differently outside the official simulator.
- Catalog prices are missing for many products.
- The published score is from the released 200-session public set; private performance is unknown.
- SQLite FTS5 availability is required in the Python runtime.

## AI / Model Disclosure

The final submission uses no hosted API, LLM, transformer, dense encoder, Hugging Face asset, or external service at runtime. It has zero API cost and reports zero prompt/completion tokens. BLaIR was evaluated during development, but it is not included in the final package.

## Team Contribution

**Solo participant.** All system design, experimentation, implementation, evaluation, packaging, documentation, and demo production were completed by one participant.

## Repository Guide

```text
submission/agent.py              final no-dense Agent
submission/requirements.txt      zero third-party dependencies
submission/README.md             package-specific instructions
demo.py                           three-turn YouTube demo
tools/verify_submission.py        unchanged-evaluator import bridge
docs/experiment_log.md            controlled experiment history
docs/architecture_ablation_report.md deployment decision evidence
```
