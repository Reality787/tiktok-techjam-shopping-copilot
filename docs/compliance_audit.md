# V5.9 Leakage, Provenance, and Clarification Audit

Audit date: 2026-08-31  
Audited commit: `f0b6652ca1b19f4cb6604b7d1e00513696a9c399`  
Audited entry point: `starter/agent.py`

## Executive result

| Check | Result |
|---|---|
| Public-set or result-file access at Agent runtime | PASS |
| Hard-coded public target or sample rule | PASS |
| Popularity-prior provenance | PASS: catalog metadata only |
| Works when `public_set.jsonl` and result JSON files are unavailable | **YES** |
| Offline smoke test with cached model/assets | PASS |
| Clean-machine offline packaging | ACTION REQUIRED before submission |
| Restricted-`other` ablation | REJECTED; V5.9 restored |

The **YES** above is unconditional with respect to public development artifacts:
neither `data/public_set.jsonl` nor any result JSON is a runtime dependency. It
assumes the legitimate runtime dependencies listed below are installed or
packaged. A completely clean offline host still needs the BLaIR model snapshot
and product-embedding asset staged before evaluation.

## 1. Leakage and sample-specific-rule audit

The complete `starter/agent.py` source and its imports were inspected. It does
not import a local helper module. `starter/__init__.py` is only a package marker.

The following strings and patterns are absent from Agent code:

- `public_set.jsonl`
- `ground_truth`
- `sample_id`
- `intent_card`
- `behavior`
- `results.json`
- `local_evaluator`
- evaluator imports or calls
- hard-coded `B0...` ASIN literals
- public-target frequency tables
- result-derived lookup tables
- public-sample-specific rules

`parent_asin` occurs only when reading IDs from the frozen catalog, creating the
in-memory FTS index, and formatting recommendation output. No literal catalog
ASIN is embedded in the source.

The Agent ignores `user_profile` in V5.9. It receives only `session_id`,
`user_message`, `turn`, and `top_k` after reset. Scenario labels and evaluator
state are never provided to or reconstructed by the Agent.

## 2. Runtime file access

An offline smoke test was run with both `HF_HUB_OFFLINE=1` and
`TRANSFORMERS_OFFLINE=1`. The audit hook was configured to fail immediately if
a path containing `public_set` or `results.json` was opened. Agent construction,
reset, one dense/BM25 response, and ten recommendations all succeeded.

Project files read at runtime:

1. `starter/agent.py` (plus ordinary Python bytecode cache files)
2. `data/catalog.jsonl`
3. `data/blair_product_asins.json`
4. `data/blair_product_embeddings.npy`

External runtime assets and packages:

1. Hugging Face model `hyp1231/blair-roberta-base`
2. Cached model revision `88adfe2b621cb202dee9aabb19b59de8f622844c`
3. Model configuration, tokenizer files, and `model.safetensors`
4. Python 3.11 plus NumPy, PyTorch, tqdm, Transformers, and SQLite FTS5

Files explicitly not read by Agent runtime include the public set, evaluator
source, experiment log, baseline results, all `v*_results.json` files, tests,
and documentation.

## 3. Precomputed-asset provenance

| Asset | Provenance | Integrity result |
|---|---|---|
| `catalog.jsonl` | Official frozen 50,000-product participant catalog | 50,000 rows |
| `blair_product_asins.json` | `parent_asin` values copied in catalog row order | 50,000 entries; exact order match |
| `blair_product_embeddings.npy` | BLaIR CLS embeddings of catalog-visible product text | `(50000, 768)`, `float32`, sampled norms = 1.0 |
| SQLite FTS5 index | Built in memory at Agent startup from catalog text | Not persisted |
| Popularity map | Recomputed at startup from catalog ratings | Not persisted |

Dense product text is the concatenation of these catalog-visible fields:
`title`, `categories`, `features`, `details`, and `description`. It is tokenized
by BLaIR, truncated to 256 tokens, represented by the final-layer CLS vector,
and L2-normalized. The ASIN cache is used only to verify that embedding rows are
still aligned with the frozen catalog.

Asset SHA-256 values used for this audit:

```text
catalog.jsonl
DA979B05A68AF864CB0DCF9EE6A81C010C7E66A57978AD286C7A2E005FC69A67

blair_product_asins.json
BAB53F3972BA8A390E253CE3A97F976DBD424BBBC91414413CB86AA7B8DA452B

blair_product_embeddings.npy
0EB47F3CB007DF9EEB2CFB73BB9CABA7550211AD73E910653B267C99584C711E
```

No public session, target, result, sample ID, or scenario label participates in
the construction of any precomputed asset.

## 4. Popularity-prior provenance and formula

V5.9 reads only two participant-visible catalog fields for the prior:
`rating_number` and `average_rating`. Price, store, public target frequency,
public ground truth, result files, and session labels are not used.

For each catalog product:

```text
review_count = max(0, float(rating_number or 0))
rating = clamp(float(average_rating or 5), 1, 5)
quality_fraction = (rating - 1) / 4
popularity = log1p(review_count * quality_fraction)
```

For a product at zero-based position `i` in the already selected Top-10:

```text
rerank_score = -i + 0.75 * popularity
```

The logarithm limits domination by very large review counts. The rating-derived
fraction discounts popular but low-quality products. A missing rating defaults
to 5 so that missing quality data preserves the earlier count-only behavior.
The operation only reorders an existing Top-10 and cannot affect membership,
HitRate, or MTTC.

## 5. Offline reproducibility

Verified local environment:

| Dependency | Version |
|---|---:|
| Python | 3.11.16 |
| NumPy | 2.4.6 |
| PyTorch | 2.13.0+cpu |
| tqdm | 4.70.0 |
| Transformers | 5.16.1 |
| huggingface_hub | 1.29.0 |
| SQLite | 3.53.2 with FTS5 |

Current clean-machine risks:

- `blair_product_embeddings.npy` is 153,600,128 bytes and is currently
  untracked by Git.
- `blair_product_asins.json` is also currently untracked.
- The local BLaIR `model.safetensors` is 498,604,904 bytes and lives in the
  user Hugging Face cache, not the repository.
- Without the embedding cache, Agent code can regenerate embeddings from the
  catalog and model, but this is much slower and requires write access.
- Without either a local model snapshot or network access, `from_pretrained`
  cannot initialize on a clean evaluator host.

Before final submission, stage the model and embedding assets through an
organizer-approved artifact mechanism (for example, a provided release bundle
or Git LFS if permitted), document their checksums, and test from a clean
offline environment. Do not assume the evaluator shares the developer's Hugging
Face cache.

## 6. V5.9 clarification usage

V5.9 returns the constant `ask_attribute = "other"`. The 200-session result file
contains enough information to reconstruct the number of Agent calls: a hit
session calls through its hit turn, and a miss calls all ten turns. This gives
548 total calls.

| Attribute | Total | Share | Boundary | Browsing | Buying | Intent Override |
|---|---:|---:|---:|---:|---:|---:|
| category | 0 | 0% | 0 | 0 | 0 | 0 |
| material | 0 | 0% | 0 | 0 | 0 | 0 |
| color | 0 | 0% | 0 | 0 | 0 | 0 |
| size | 0 | 0% | 0 | 0 | 0 | 0 |
| style | 0 | 0% | 0 | 0 | 0 | 0 |
| brand | 0 | 0% | 0 | 0 | 0 | 0 |
| budget | 0 | 0% | 0 | 0 | 0 | 0 |
| feature | 0 | 0% | 0 | 0 | 0 | 0 |
| use_case | 0 | 0% | 0 | 0 | 0 | 0 |
| **other** | **548** | **100%** | **30** | **202** | **191** | **125** |
| `None` | 0 | 0% | 0 | 0 | 0 | 0 |

Per-turn `other` calls:

| Turn | Calls | Share of all calls |
|---:|---:|---:|
| 1 | 200 | 36.50% |
| 2 | 175 | 31.93% |
| 3 | 87 | 15.88% |
| 4 | 41 | 7.48% |
| 5 | 14 | 2.55% |
| 6 | 10 | 1.82% |
| 7 | 8 | 1.46% |
| 8 | 6 | 1.09% |
| 9 | 4 | 0.73% |
| 10 | 3 | 0.55% |

## 7. Restricted-`other` ablation

The controlled ablation changed only clarification selection. Recognized
footwear, apparel, jewelry, and accessory categories were routed through
category-appropriate specific attributes without repetition. `other` was used
only when no reliable product-family mapping existed or the specific sequence
was exhausted. Retrieval, fusion, conversation state, popularity, and ranking
were unchanged.

| Version | HitRate@10 | MRR | MTTC | Efficiency | TechnicalScore |
|---|---:|---:|---:|---:|---:|
| V5.9 normal | 0.990 | 0.781929 | 2.750 | 0.8250 | **0.894579** |
| Restricted `other` | 0.980 | 0.772375 | 3.690 | 0.7310 | 0.867912 |
| Delta | -0.010 | -0.009554 | +0.940 | -0.0940 | **-0.026667** |

Scenario comparison:

| Scenario | Normal Hit | Restricted Hit | Normal MRR | Restricted MRR | Normal MTTC | Restricted MTTC |
|---|---:|---:|---:|---:|---:|---:|
| Boundary | 1.0000 | 1.0000 | 0.795000 | 0.825000 | 3.000 | 4.300 |
| Browsing | 1.0000 | 0.9875 | 0.768884 | 0.771607 | 2.525 | 3.7875 |
| Buying | 0.9875 | 0.9875 | 0.766354 | 0.741205 | 2.400 | 3.175 |
| Intent Override | 0.966667 | 0.933333 | 0.853889 | 0.840000 | 4.200 | 4.600 |

The restricted policy gained no sessions, lost two, delayed 75, and made none
arrive earlier. Its TechnicalScore is 0.026667 below V5.9. The ablation is
rejected and the original V5.9 Agent is restored.

Interpretation: current performance depends materially on the public simulator's
documented ability to disclose any undisclosed constraint for `other`. This is
legal under the published interface, but it is a generalization risk if private
customer behavior treats `other` differently. The score loss is too large to
replace V5.9 without evidence of such a private-policy change.
