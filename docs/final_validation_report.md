# V5.9 Final Validation Report — Rank Diagnostics and Miss Analysis

## Executive conclusion

The original V5.9 result was regenerated without changing the Agent or official evaluator. The reproduced metrics match the recorded champion exactly: HitRate@10 **0.990**, MRR **0.781929**, MTTC **2.750**, Efficiency **0.8250**, and TechnicalScore **0.894579**.

The remaining MRR loss is **not mainly a rank-2 or rank-3 problem**. Of the 0.218071 gap from perfect rank-1 MRR, rank 4–10 accounts for **0.126405 (57.96%)**, rank 2–3 for **0.081667 (37.45%)**, and the two misses for **0.010000 (4.59%)**. Rank 6–10 is the largest single loss bucket.

The two misses have different causes:

- `public_0020`: **Retrieval failure**. The target never enters either Top-100 retriever or their initial union. Its best observed component rank is BM25 rank 117 on turn 1; later clarification makes it rank 277/281, while BLaIR remains rank 494–711.
- `public_0144`: **Reranking/fusion-cutoff failure**. The target is retrieved at BM25 rank 97 after the override but BLaIR ranks it 212; weighted RRF places it at full fusion rank 112, so it never reaches the recommendation set. The final catalog-quality reranker is not responsible because the target never reaches its input.

The Intent Override state is imperfect: the old preference remains in conversation history, while the new preference is also applied. However, a controlled diagnostic query that removes only the old preference and preserves all other history makes this target worse (BM25 97 → 101, BLaIR 212 → 677, initial-pool membership true → false). Therefore the stale state is a generalization risk, but **not the direct cause of this public miss**.

## Validation identity

- Git HEAD during regeneration: `2a85630302d30b0be5bc00a5ef0cc15812a97a0b`
- `starter/agent.py` matches algorithm commit `f0b6652` exactly.
- `starter/agent.py` SHA-256: `41AD53BA6A3692BD560BBB8D59CF06B98F6E6670B4513FB08D051513FBB93C1A`
- `evaluator/local_evaluator.py` SHA-256: `84EA899707452DE249CA62ABEE77C4B40AB7A3139B5CC798AC30C9F521F91B30`
- Regenerated `results.json` SHA-256: `904ACABE70DFF5CD5405C7F1AAC0905071A4FB372F3220D8D47ABD4573AE8CEC`
- Neither `starter/agent.py` nor `evaluator/local_evaluator.py` was modified during this analysis.

## Reproduced evaluator metrics

| Scope | N | HitRate@10 | MRR | MTTC |
|---|---:|---:|---:|---:|
| Overall | 200 | 0.990000 | 0.781929 | 2.750 |
| Boundary | 10 | 1.000000 | 0.795000 | 3.000 |
| Browsing | 80 | 1.000000 | 0.768884 | 2.525 |
| Buying | 80 | 0.987500 | 0.766354 | 2.400 |
| Intent Override | 30 | 0.966667 | 0.853889 | 4.200 |

Overall Efficiency is 0.8250 and TechnicalScore is 0.894579.

## Rank diagnostics

### Rank distribution

| Scope | Rank 1 | Rank 2 | Rank 3 | Rank 4–5 | Rank 6–10 | Miss |
|---|---:|---:|---:|---:|---:|---:|
| Overall | 137 | 22 | 8 | 15 | 16 | 2 |
| Boundary | 7 | 1 | 0 | 2 | 0 | 0 |
| Browsing | 52 | 12 | 4 | 5 | 7 | 0 |
| Buying | 54 | 7 | 4 | 6 | 8 | 1 |
| Intent Override | 24 | 2 | 0 | 2 | 1 | 1 |

### Accuracy and successful-session rank

| Scope | Top-1 Accuracy | Top-3 Accuracy | Median rank among hits | Mean rank among hits |
|---|---:|---:|---:|---:|
| Overall | 0.685000 | 0.835000 | 1.0 | 1.929293 |
| Boundary | 0.700000 | 0.800000 | 1.0 | 1.800000 |
| Browsing | 0.650000 | 0.850000 | 1.0 | 1.962500 |
| Buying | 0.675000 | 0.812500 | 1.0 | 2.075949 |
| Intent Override | 0.800000 | 0.866667 | 1.0 | 1.482759 |

### Source of the MRR gap

The table decomposes `1.0 - MRR = 0.218071` by observed rank bucket.

| Rank bucket | Absolute MRR loss | Share of total loss |
|---|---:|---:|
| Rank 2 | 0.055000 | 25.22% |
| Rank 3 | 0.026667 | 12.23% |
| Rank 4–5 | 0.058250 | 26.71% |
| Rank 6–10 | 0.068155 | 31.25% |
| Miss | 0.010000 | 4.59% |

Rank 4–10 contributes 57.96% of the total loss and 60.75% of the loss among successful sessions. The main ranking opportunity is therefore to promote the relatively small tail of rank 4–10 hits, especially Buying, without disturbing the existing 137 rank-1 sessions.

## Miss 1 — `public_0020`

### Target and classification

- Scenario: Buying
- Target parent ASIN: `B08P4SSFX4`
- Target: `Funny Saying Novelty Gift ideas - My Favorite People Call Me Grandma Long Sleeve T-Shirt`
- Coarse category exposed to the Agent: `Novelty Women`
- Classification: **Retrieval failure**
- Why: the target is absent from BM25 Top 100 and BLaIR Top 100 on all ten turns, so fusion and the final reranker never receive it.

The available target constraints are `cotton`, `color: grey`, a long generic fabric-composition string, and `Imported`. All are disclosed by turn 3. They describe many catalog items and do not expose the distinctive “My Favorite People Call Me Grandma” title phrase.

### Conversation-state evolution

- Turn 1 appends the category and `cotton` requirement.
- Turn 2 appends `color: grey` and the fabric-composition string.
- Turn 3 appends `Imported`.
- Turns 4–10 receive “I don't have an additional preference for other.” V5.9 correctly recognizes these as no-information replies, does not append them, and keeps the same search history.
- The shown-product set grows by 10 distinct products each turn, from 10 after turn 1 to 100 after turn 10.

### Complete trajectory

`—` means that the target was absent from that stage. “Pool” is the union of BM25 Top 100 and BLaIR Top 100. The BLaIR rank is still measured on no-information turns, although V5.9 deliberately uses BM25-only exploration for the actual recommendations on those turns.

| Turn | User message | Ask | Recommendations | BM25 rank | BLaIR rank | Pool | Full fusion rank | Pre/post rerank |
|---:|---|---|---|---:|---:|:---:|---:|---|
| 1 | I'm looking for Novelty Women. A key requirement is: cotton. | other | `B01JOTZKE8, B00LIO1UM4, B09M24W3N2, B07NQLKVW6, B0834JB9YC, B07F96YNJD, B018BHRNSK, B076K5M3GQ, B07WSSZ1Q8, B07S2ZQZWJ` | 117 | 711 | No | — | — / — |
| 2 | For that, what matters is: color: grey; Solid colors: 100% Cotton; Heather Grey: 90% Cotton, 10% Polyester; All Other Heathers: 50% Cotton, 50% Polyester. | other | `B077QM3PGY, B01GJ0LYCM, B073RNZ1XP, B01EW382K0, B01BD4MHHK, B016OUFYTG, B01719SV4O, B06XK73TN8, B01N55AG7L, B01NCZJA3N` | 277 | 494 | No | — | — / — |
| 3 | For that, what matters is: Imported. | other | `B076CX11MQ, B01MQ6VMQM, B077D111YP, B01LXQ05CY, B0748JCM4K, B01N989YEM, B071CVKC4M, B06XCNCZ2J, B06XW3CVPV, B01LWTSGV5` | 281 | 568 | No | — | — / — |
| 4 | I don't have an additional preference for other. | other | `B072JJCFK8, B073426Q26, B071RTD6WK, B072BH1NWG, B01CAKBX30, B06XNTNTSY, B0777XZK6H, B01DLHNSAM, B01C1FM658, B076281S73` | 281 | 568 | No | n/a (BM25-only) | — / — |
| 5 | I don't have an additional preference for other. | other | `B077P16HVF, B0714KB949, B076J95B7F, B0765FLWP2, B0741YG3MH, B077K896TB, B0767V7DVQ, B077TW1Y5N, B01MSQHNUO, B0777NWW68` | 281 | 568 | No | n/a (BM25-only) | — / — |
| 6 | I don't have an additional preference for other. | other | `B075VMGDRR, B0772Y9KVC, B01CK85JIM, B0735SB97C, B073KLJJZR, B074JPGP9P, B01N04KNF9, B06XXQHT66, B0776NKPXC, B06X9CY1V5` | 281 | 568 | No | n/a (BM25-only) | — / — |
| 7 | I don't have an additional preference for other. | other | `B072J8WB1K, B01HOQZ1YC, B01LZ3V5HV, B075Y7B3SY, B01M4HJ1VP, B071DVNWLP, B071DSW9NL, B01AO1K14Y, B076XKBQSN, B01N1NOWOU` | 281 | 568 | No | n/a (BM25-only) | — / — |
| 8 | I don't have an additional preference for other. | other | `B0748D3JHK, B075MP5V6J, B075WXF961, B01L0Q00G6, B071GRCWNP, B076HWTRY2, B077MBQZGC, B01B4S96UQ, B074L7T2WZ, B074HKH121` | 281 | 568 | No | n/a (BM25-only) | — / — |
| 9 | I don't have an additional preference for other. | other | `B01N5USL1E, B071DPGH71, B01GC3M394, B076TKZLSY, B071CZCXVW, B07768GRRN, B01LVUQ1DB, B01KH6TWDM, B071Z9PCLK, B075WN8P2W` | 281 | 568 | No | n/a (BM25-only) | — / — |
| 10 | I don't have an additional preference for other. | other | `B01IB6UUUY, B01N2OXZR7, B07669D9YX, B01EXV6CYE, B0170P0174, B077JG3VBR, B01COOOFLE, B076J26NGC, B01HM1CQEM, B01HU5VJW0` | 281 | 568 | No | n/a (BM25-only) | — / — |

### General failure pattern

This is a target-identifiability problem: the disclosed constraints are high-frequency catalog terms, while the product's discriminative title semantics never enter the conversation. Adding more generic constraints actually pushes the lexical target from rank 117 to 281. This pattern can generalize to novelty apparel, slogan products, gifts, and other dense catalog clusters where many items share material, color, and import metadata.

## Miss 2 — `public_0144`

### Target and classification

- Scenario: Intent Override
- Target parent ASIN: `B08LMMDYV7`
- Target: `URBAN REPUBLIC Women's Winter Jacket - Heavyweight Water Resistant Expedition Faux-Fur Lined Parka Jacket`
- Coarse category exposed to the Agent: `Jackets & Vests Down Jackets & Parkas`
- Classification: **Reranking/fusion-cutoff failure**
- Why: the target is in the initial pool through BM25 at rank 97, but weighted RRF places it at rank 112. It never reaches the final Top-10 input, so the quality-adjusted popularity reranker cannot promote or demote it.

### Intent Override state audit

- Override occurs on turn 4.
- The 30 products shown before the override are cleared and become eligible again; the post-response shown set contains only the 10 new-intent recommendations.
- Old intent `Zipper closure` is **not removed** from history.
- New intent `polyester` is present and active.
- Actual turn-4 component ranks with retained history: BM25 97, BLaIR 212, initial pool yes, full fusion 112.
- Controlled counterfactual removing only `Zipper closure` while retaining every other message: BM25 101, BLaIR 677, initial pool no, no fusion rank.
- A stricter reduced-state query using category plus new intent only is worse again: BM25 102 and BLaIR 824.
- Conclusion: the stale old preference is an architectural risk but helped this target's retrieval; deleting it would not recover this miss.

### Conversation-state evolution

- Turns 1–3 are ineligible for scoring until the override. The Agent appends the old preference and subsequently disclosed constraints.
- Turn 4 appends the override message and clears prior shown products, but retains old text in history.
- Turns 5–10 are no-information replies; history stays fixed and the Agent switches to BM25-only exploration.
- After the override, the shown-product set grows from 10 to 70 by turn 10. This is insufficient to reach a target at BM25 rank 97, especially because some turn-4 hybrid recommendations overlap the BM25 head.

### Complete trajectory

| Turn | Eligible | User message | Ask | Recommendations | BM25 rank | BLaIR rank | Pool | Full fusion rank | Pre/post rerank |
|---:|:---:|---|---|---|---:|---:|:---:|---:|---|
| 1 | No | I'm looking for Jackets & Vests Down Jackets & Parkas. Zipper closure | other | `B01LYCJSER, B07JCXYC2D, B07Z7JMYXT, B08D9MX2YY, B07CZGMNML, B0056QQNEA, B072LW2R4F, B088Y6BN67, B09JX1Q6RY, B07GB6H1ZW` | 98 | 207 | Yes | 110 | — / — |
| 2 | No | For that, what matters is: polyester; 100% Polyester. | other | `B081BHJZWZ, B07BR2J71F, B076TTCM7S, B00LEOX31O, B013WL5U2G, B01LOS71XK, B0817DNG8B, B09KGWRHHX, B09D112TGF, B07Z9D8DXZ` | 100 | 167 | Yes | 100 | — / — |
| 3 | No | For that, what matters is: Imported; Zipper closure. | other | `B010OR70F6, B01LDBLG9S, B00YXOCC9Q, B08R6J137C, B0995HJKRX, B07R9Y26PY, B07YWBTYNT, B07TPY8NVR, B09BNGGPLB, B07GB8FSKJ` | 97 | 109 | Yes | 107 | — / — |
| 4 | Yes | Actually, ignore my earlier preference. What I need is: polyester. | other | `B07BR2J71F, B07CZGMNML, B09JX1Q6RY, B081BHJZWZ, B076TTCM7S, B088Y6BN67, B013WL5U2G, B08D9MX2YY, B0817DNG8B, B00LEOX31O` | 97 | 212 | Yes | 112 | — / — |
| 5 | Yes | I don't have an additional preference for other. | other | `B01LOS71XK, B09D112TGF, B07RS44M91, B07TPY8NVR, B00KU0YXQC, B010OR70F6, B07Y8YH7GN, B01GHS9PUE, B072LW2R4F, B07T7YHRN7` | 97 | 212 | Yes | n/a (BM25-only) | — / — |
| 6 | Yes | I don't have an additional preference for other. | other | `B01J6KNXTO, B01LYCJSER, B07JCXYC2D, B0995HJKRX, B07Z7JMYXT, B07P5GYCWN, B07Z9D8DXZ, B07YX8QZM8, B0BCK59834, B0056QQNEA` | 97 | 212 | Yes | n/a (BM25-only) | — / — |
| 7 | Yes | I don't have an additional preference for other. | other | `B01LDBLG9S, B09KGWRHHX, B00L287GQU, B09L5L9463, B013EDSRD6, B08TTDX89T, B09GL52KHY, B0B87BPPH5, B01N1HSW0Q, B00YXOCC9Q` | 97 | 212 | Yes | n/a (BM25-only) | — / — |
| 8 | Yes | I don't have an additional preference for other. | other | `B07MD54RM5, B0052BABM4, B016P7F7CM, B00DDFK0DQ, B07R9Y26PY, B08SS3Y79W, B00XK86P76, B07GB8FSKJ, B0738JQHD3, B07XL1J5H8` | 97 | 212 | Yes | n/a (BM25-only) | — / — |
| 9 | Yes | I don't have an additional preference for other. | other | `B076BRN7C1, B07VVWPQ4Y, B07YWBTYNT, B08HHB8DZJ, B0B68X2DMM, B00KTF9AZM, B0059CKI5G, B09BNGGPLB, B07X6DL9HV, B07GB6H1ZW` | 97 | 212 | Yes | n/a (BM25-only) | — / — |
| 10 | Yes | I don't have an additional preference for other. | other | `B08LC6VQHH, B00VFMG51A, B07XDJX81Q, B08R6J137C, B07D8W778T, B07Y1B33L4, B074N3DPYZ, B07XLNJXDW, B07MP12XC6, B075KFSRZJ` | 97 | 212 | Yes | n/a (BM25-only) | — / — |

### General failure pattern

This is a deep-candidate starvation problem. A target barely inside one retriever's Top 100 receives no support from the other retriever, falls below the fusion cutoff, and cannot be reached by the limited number of post-override exploration pages. This may generalize to asymmetric hybrid cases where BM25 and dense retrieval strongly disagree, particularly when an override leaves fewer eligible turns.

## Failure taxonomy summary

| Sample | Retrieval | Reranking | State | Clarification | Final classification |
|---|:---:|:---:|:---:|:---:|---|
| `public_0020` | Target absent from both Top 100 | Not reached | No override | All available constraints disclosed | **Retrieval failure** |
| `public_0144` | Target in BM25 Top 100 | Full RRF rank 112; cutoff excludes target | Old value persists but is not causal | Constraints already exhausted | **Reranking/fusion-cutoff failure** |

Neither miss is caused by the final popularity reranker: both targets have `rerank_pre_rank = null` and `rerank_post_rank = null` on every eligible turn because they never enter the final list supplied to that reranker.

## Reproducible tooling and artifacts

Tools added to the repository:

- `tools/analyze_results.py`: reads only official `results.json`; computes overall and per-scenario rank bins, Top-1/Top-3 accuracy, successful-session median/mean rank, and MRR-loss attribution.
- `tools/trace_failures.py`: discovers all misses from `results.json`, replays the official deterministic dialogue, and instruments the unchanged V5.9 methods to record stage ranks and state transitions.

Commands, run from the project root:

```powershell
python -m evaluator.local_evaluator
python tools/analyze_results.py results.json --output local_artifacts/v59_rank_diagnostics.json
python tools/trace_failures.py --results results.json --dataset data/public_set.jsonl --catalog data/catalog.jsonl --output local_artifacts/v59_failure_traces.json
```

Archived outputs:

- `local_artifacts/v59_regenerated_results.json`
- `local_artifacts/v59_rank_diagnostics.json`
- `local_artifacts/v59_failure_traces.json`

The raw failure-trace JSON is the authoritative complete record and includes every turn's history before/after, shown-ASIN set before/after, disclosed constraints, override/no-information flags, component ranks, fusion ranks, final recommendations, and target rank.

## Scope boundary and next decision

No scoring optimization was attempted. These diagnostics establish that V5.9's MRR opportunity is predominantly the rank 4–10 tail, while the two misses are one candidate-recall failure and one fusion-depth failure. They do **not** by themselves establish whether BLaIR's approximately 650 MB deployment cost is justified; that question requires a separate controlled offline-dependency ablation against the frozen V5.9 baseline.
