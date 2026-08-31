# Track 4 Experiment Log

This log is the source of truth for controlled public-set experiments. Run every
experiment from the repository root with the frozen 50,000-product catalog and
the official 200-session evaluator.

```powershell
python -m evaluator.local_evaluator
```

Change one major factor at a time. Keep a change only after comparing the full
metric set and all four scenario hit rates; TechnicalScore alone is not enough.

## Results

| Version | Main change | HitRate@10 | MRR | MTTC | Efficiency | TechnicalScore | Boundary Hit | Browsing Hit | Buying Hit | Intent Override Hit |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V0 | Official stateless BM25 baseline | 0.125 | 0.068034 | 9.810 | 0.1190 | 0.106710 | 0.0000 | 0.0250 | 0.2375 | 0.133333 |
| V1 | BM25 with concatenated conversation memory | 0.270 | 0.151381 | 8.600 | 0.2400 | 0.228414 | 0.2000 | 0.0875 | 0.3500 | 0.566667 |
| V2 | V1 plus BLaIR dense retrieval and 1:1 RRF | 0.285 | 0.116827 | 8.455 | 0.2545 | 0.228448 | 0.1000 | 0.1375 | 0.3500 | 0.566667 |
| V2.1 | V2 with fixed BM25:BLaIR weight 2:1 | 0.295 | 0.126516 | 8.440 | 0.2560 | 0.236655 | 0.2000 | 0.1250 | 0.3750 | 0.566667 |
| V2.2 | Query-aware 3:1 / 2:1 / 1:1 dynamic RRF | 0.295 | 0.126516 | 8.440 | 0.2560 | 0.236655 | 0.2000 | 0.1250 | 0.3750 | 0.566667 |
| V2.3 | V2.2 plus protected BM25 Top 3, hybrid fills the remaining slots | 0.305 | 0.155599 | 8.390 | 0.2610 | 0.251380 | 0.2000 | 0.1250 | 0.3875 | 0.600000 |
| V2.4 | V2.3 plus active clarification with the universal `other` attribute | 0.890 | 0.564899 | 3.350 | 0.7650 | 0.767470 | 0.9000 | 0.9000 | 0.8875 | 0.866667 |
| V3 (rejected) | V2.4 plus structured category/constraint state and override cleanup | 0.870 | 0.598837 | 3.535 | 0.7465 | 0.763951 | 0.9000 | 0.8750 | 0.8625 | 0.866667 |
| V3.1 (rejected) | V2.4 BM25 keeps raw memory; only BLaIR uses structured state | 0.880 | 0.573103 | 3.460 | 0.7540 | 0.762731 | 0.9000 | 0.9000 | 0.8500 | 0.900000 |
| V3.2 | V2.4 plus dialogue-boilerplate stopword filtering for BM25 | 0.880 | 0.600347 | 3.405 | 0.7595 | 0.772004 | 1.0000 | 0.9000 | 0.8500 | 0.866667 |
| V3.3 (rejected) | V3.2 with BM25 protected head reduced from 3 to 2 | 0.875 | 0.602550 | 3.450 | 0.7550 | 0.769265 | 1.0000 | 0.9000 | 0.8375 | 0.866667 |
| V4 | V3.2 plus cross-turn recommendation diversification and override reset | 0.975 | 0.635393 | 2.780 | 0.8220 | 0.842518 | 1.0000 | 1.0000 | 0.9625 | 0.933333 |
| V4.1 | V4 ignores no-information customer replies in retrieval memory | 0.980 | 0.640621 | 2.790 | 0.8210 | 0.846386 | 1.0000 | 1.0000 | 0.9750 | 0.933333 |
| V4.2 | V4.1 uses BM25-only deep pagination after constraints are exhausted | 0.990 | 0.637796 | 2.750 | 0.8250 | 0.851339 | 1.0000 | 1.0000 | 0.9875 | 0.966667 |
| V4.3 (rejected) | V4.2 alternates top/deep BM25 bands from a 200-item pool | 0.970 | 0.631337 | 2.855 | 0.8145 | 0.837301 | 1.0000 | 0.9875 | 0.9625 | 0.933333 |
| V5 | V4.2 reranks only selected Top-10 with a light review-count prior | 0.990 | 0.653456 | 2.750 | 0.8250 | 0.856037 | 1.0000 | 1.0000 | 0.9875 | 0.966667 |
| V5.1 | V5 doubles the in-list popularity weight from 0.15 to 0.30 | 0.990 | 0.715508 | 2.750 | 0.8250 | 0.874652 | 1.0000 | 1.0000 | 0.9875 | 0.966667 |
| V5.2 | V5.1 raises the in-list popularity weight from 0.30 to 0.45 | 0.990 | 0.742454 | 2.750 | 0.8250 | 0.882736 | 1.0000 | 1.0000 | 0.9875 | 0.966667 |
| V5.3 | V5.2 raises the in-list popularity weight from 0.45 to 0.60 | 0.990 | 0.766403 | 2.750 | 0.8250 | 0.889921 | 1.0000 | 1.0000 | 0.9875 | 0.966667 |
| V5.4 | V5.3 discounts review-count popularity by a 1-5 star quality fraction | 0.990 | 0.769312 | 2.750 | 0.8250 | 0.890794 | 1.0000 | 1.0000 | 0.9875 | 0.966667 |
| V5.5 (rejected) | V5.4 reranks 20 candidates instead of 10 for router-classified vague queries | 0.990 | 0.768145 | 2.745 | 0.8255 | 0.890543 | 1.0000 | 1.0000 | 0.9875 | 0.966667 |
| V5.6 (rejected) | V5.4 appends anonymized profile preference tags only to the dense query | 0.990 | 0.769480 | 2.720 | 0.8280 | 0.891444 | 1.0000 | 1.0000 | 0.9875 | 0.966667 |
| V5.7 (rejected) | V5.4 applies dense profile tags only when the router favors BM25 | 0.990 | 0.765347 | 2.720 | 0.8280 | 0.890204 | 1.0000 | 1.0000 | 0.9875 | 0.966667 |
| V5.8 (rejected) | V5.4 limits dense profile tags to first-turn specific queries | 0.990 | 0.767599 | 2.745 | 0.8255 | 0.890380 | 1.0000 | 1.0000 | 0.9875 | 0.966667 |
| V5.9 | V5.4 raises the quality-adjusted popularity weight from 0.60 to 0.75 | 0.990 | 0.781929 | 2.750 | 0.8250 | 0.894579 | 1.0000 | 1.0000 | 0.9875 | 0.966667 |
| V5.9 restricted-other (rejected) | V5.9 replaces `other` with category-routed specific clarification attributes | 0.980 | 0.772375 | 3.690 | 0.7310 | 0.867912 | 1.0000 | 0.9875 | 0.9875 | 0.933333 |
| V5.9-no-dense (delivery candidate) | Strict V5.9 ablation removing only BLaIR model, embeddings, and dense candidate branch | 0.990 | 0.763982 | 2.710 | 0.8290 | 0.889995 | 1.0000 | 1.0000 | 0.9875 | 0.966667 |

## Current baseline verification

- Verified on 2026-08-30 with Python 3.11.16 and the official evaluator.
- Current `starter/agent.py` is V5.9: it retains V4.2's retrieval and
  cross-turn diversification, then reranks only the selected Top-10 with a
  quality-adjusted review-count prior at weight 0.75.
- The cached BLaIR artifacts were loaded successfully; product embeddings were
  not regenerated. The embedding matrix is `(50000, 768)` and the ASIN cache has
  50,000 entries.
- V2.2 exactly reproduces V2.1's aggregate and per-scenario metrics. The current
  routing heuristic therefore has no measured public-set benefit.
- The run used CPU-only BLaIR inference and took roughly 3-4 minutes. Network
  access was disabled to match a possible final-scoring environment.
- V2.4 reused the same offline model and embedding caches. Its full run took
  roughly 1.7 minutes because successful sessions ended much earlier.

## Decisions and observations

1. Conversation memory is the largest verified improvement so far.
2. Dense retrieval improves Browsing recall relative to V1, but reduces MRR.
3. Fixed 2:1 weighted RRF recovers some ranking quality while retaining part of
   the dense-retrieval recall gain.
4. The V2.2 specificity router does not change measured results and should not
   be treated as an improvement over V2.1.
5. V2.3 is the new verified champion. It adds two hits without losing any V2.2
   hits, raises MRR by 0.029083, and improves MTTC by 0.05 turns. Keep it.
6. V2.3 improves Buying and Intent Override while holding Browsing Hit at 0.125.
   Browsing MRR falls from 0.043155 to 0.030223, so Browsing remains the weakest
   high-volume scenario and needs a separate controlled experiment.
7. V2.4 is the new verified champion. Active clarification adds 118 hits and
   loses one V2.3 hit, raises Browsing Hit from 0.125 to 0.900, and improves MRR
   and MTTC at the same time. Keep it.
8. The one lost legacy hit is a Browsing session. It is outweighed by 63 gained
   Browsing hits, but should remain visible when future state parsing is tested.
9. V3 improves MRR by 0.033938, but loses five V2.4 hits while gaining only one
   and makes MTTC 0.185 turns worse. Its TechnicalScore is 0.003519 below V2.4,
   so the structured-state code was rejected and V2.4 remains the champion.
10. V3.1 limits structured state to the dense query while preserving V2.4's raw
    BM25 query. It gains one Intent Override hit but loses three Buying hits; its
    TechnicalScore is 0.004739 below V2.4, so it is rejected. Structured parsing
    should not replace either retrieval query without a more robust parser.
11. V3.2 removes only fixed dialogue-policy vocabulary from BM25 terms. It raises
    MRR by 0.035448 and TechnicalScore by 0.004534 over V2.4, and reaches 1.0
    Boundary Hit. It gains three sessions and loses five, however, so the next
    experiment should try to recover Buying recall without discarding its ranking
    improvement.
12. V3.3 reduces the protected BM25 head from three to two. MRR rises by only
    0.002203, while one additional Buying session is lost and MTTC worsens by
    0.045. Its TechnicalScore is 0.002739 below V3.2, so it is rejected.
13. V4 suppresses already-shown non-target products across turns and clears that
    set on an explicit intent override. It gains 19 hits without losing any V3.2
    hit, raises MRR by 0.035046, and reduces MTTC by 0.625 turns. Browsing reaches
    1.0 Hit and overall TechnicalScore improves by 0.070514. Keep it.
14. V4.1 prevents deterministic no-information replies from drifting the dense
    query after all constraints are disclosed. It gains one Buying hit without
    losing any V4 hit, raises MRR by 0.005228, and improves TechnicalScore by
    0.003868. MTTC is 0.01 worse, but the full metric trade-off is positive. Keep.
15. V4.2 switches only exhausted-constraint turns to unseen BM25 pagination. It
    gains two hits without losing any V4.1 hit and improves MTTC by 0.04. MRR
    falls by 0.002825, but HitRate reaches 0.99 and TechnicalScore improves by
    0.004953. Keep it under the stated HitRate-first priority.
16. V4.3 alternates shallow and deep BM25 result bands. It gains no new hit and
    loses four V4.2 hits across Buying, Browsing, and Intent Override. All core
    metrics regress, so the wide-jump exploration schedule is rejected.
17. V5 applies a small `log1p(rating_number)` prior only inside the already
    selected Top-10. Membership and hit timing are unchanged. It improves the
    target rank in 24 sessions, worsens none, raises MRR by 0.015660, and improves
    TechnicalScore by 0.004698. Keep it.
18. V5.1 doubles the in-list popularity weight to 0.30. Hit membership and timing
    remain identical; 57 target ranks improve and two fall from rank 1 to rank 2.
    MRR rises by 0.062052 and TechnicalScore by 0.018615. Keep it.
19. V5.2 raises the in-list popularity weight to 0.45. Top-10 membership and hit
    timing remain identical; 34 target ranks improve, one falls from rank 1 to
    rank 2, MRR rises by 0.026946, and TechnicalScore improves by 0.008084.
    Keep it as the new verified champion.
20. V5.3 raises the in-list popularity weight to 0.60. Top-10 membership and hit
    timing remain identical; 31 target ranks improve and two worsen. MRR rises
    by 0.023949 and TechnicalScore improves by 0.007185. Keep it as the new
    verified champion, but stop mechanical weight scaling and test whether an
    average-rating quality signal makes the prior more robust.
21. V5.4 multiplies review count by a quality fraction derived from the 1-5 star
    average before applying `log1p`. It improves three target ranks and worsens
    none. MRR rises by 0.002909 and TechnicalScore by 0.000873 with unchanged
    membership and timing. Keep it as the new verified champion.
22. V5.5 widens the popularity-reranked pool only for queries routed to 1:1
    fusion. It makes one Buying hit arrive one turn earlier but moves that
    target from rank 1 to rank 10. MRR falls by 0.001167 and TechnicalScore by
    0.000251, so reject it and restore V5.4.
23. V5.6 appends profile preference tags only to the BLaIR query. Overall MTTC
    improves by 0.03 and TechnicalScore by 0.000650, but 21 target ranks worsen
    versus 25 improvements. Browsing MRR falls by 0.026865 and several rank-1
    targets drop to ranks 5-9. The small aggregate gain does not justify this
    private-set risk, so reject it and restore V5.4.
24. V5.7 gates profile tags to queries where the specificity router favors
    BM25. Later Browsing turns still activate the tags; MRR falls by 0.003965
    and TechnicalScore by 0.000590 versus V5.4. Reject it.
25. V5.8 further limits profile tags to first-turn specific queries. It reduces
    the damage but remains below V5.4 by 0.001713 MRR and 0.000414
    TechnicalScore. Reject the profile-query expansion route and restore V5.4.
26. V5.9 raises the quality-adjusted popularity weight from 0.60 to 0.75. It
    improves 19 target ranks and worsens two, with four targets promoted to
    rank 1 and two demoted from rank 1 to rank 2. MRR rises by 0.012617 and
    TechnicalScore by 0.003785 while membership and timing remain unchanged.
    Keep it as the new verified champion.
27. The V5.9 restricted-other ablation maps recognized product families to a
    sequence of specific allowed attributes and uses `other` only when no
    reliable family mapping exists or the sequence is exhausted. It loses two
    hits, delays 75 sessions, raises MTTC by 0.94, and lowers TechnicalScore by
    0.026667. Reject it, restore V5.9, and record the simulator-dependence risk
    without sacrificing the verified score.
28. The strict V5.9-no-dense ablation preserves all 198 public hits and improves
    MTTC by 0.04, while MRR falls by 0.017947 and TechnicalScore by 0.004584.
    The loss is concentrated in Browsing and Intent Override ranking. On the
    validated CPU-only host, no-dense cuts exact evaluator runtime from 77.84 s
    to 32.64 s, peak working set from 1,286.3 MiB to 337.7 MiB, startup from
    14.93 s to 3.35 s, and removes 656.271 MB of dense assets. Because the score
    loss is below the predeclared 0.01 threshold and the participant kit does
    not guarantee delivery of Git LFS or Release assets, keep V5.9 as the
    public-score champion but select no-dense as the current delivery candidate.

## V5.9 popularity-prior provenance

The prior is computed independently for every catalog row using only the
participant-visible `rating_number` and `average_rating` fields:

```text
review_count = max(0, float(rating_number or 0))
rating = clamp(float(average_rating or 5), 1, 5)
quality_fraction = (rating - 1) / 4
popularity = log1p(review_count * quality_fraction)
rerank_score(i, asin) = -i + 0.75 * popularity[asin]
```

Here `i` is the zero-based position in the already selected Top-10. The score
only reorders those ten products; it cannot add or remove a Top-10 member and
therefore cannot change HitRate or MTTC. The logarithm prevents very large
review counts from dominating, while the quality fraction discounts popular
but poorly rated products. Missing ratings preserve the review-count behavior.

The implementation does not read public ground truth, target frequency,
scenario labels, evaluator results, sample IDs, or lookup tables. The prior is
recomputed from `data/catalog.jsonl` at Agent startup.

## Experiment protocol

For every new row, record:

- the single primary factor changed;
- the exact code/config baseline;
- all aggregate metrics in the table above;
- all four scenario hit rates;
- run time, hardware, and whether model or embedding caches were reused;
- a keep/reject decision based on the full metric trade-off and expected private
  set generalization.
