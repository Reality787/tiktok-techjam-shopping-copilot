# Devpost Project Description

## Project title

**Shopping Copilot — Lightweight Conversational Product Search**

## One-line pitch

An offline shopping copilot that turns an evolving conversation into precise product recommendations without an LLM API, GPU, or dense-model package.

## Problem

Online shoppers rarely express a complete product specification in one message. They start with a broad need, reveal preferences gradually, reject early suggestions, or change their mind. Traditional stateless search loses this conversational context, while large neural systems can introduce latency, cost, and deployment risk. TikTok TechJam Track 4 asks an Agent to find the exact product from a frozen 50,000-item catalog within at most ten turns.

## What it does

Shopping Copilot remembers the customer's messages, asks a useful follow-up question, and returns ranked recommendations on every turn. It avoids repeatedly showing the same items, explores deeper candidates when necessary, and re-enables relevant products when the user explicitly changes intent. Every recommendation is a valid catalog `parent_asin` compatible with the official evaluator.

## How it works

At startup, the Agent builds an in-memory SQLite FTS5 index over product titles, categories, features, details, stores, and descriptions. Each accepted user message is added to lightweight conversation memory. BM25 retrieves lexical candidates, conversation-policy boilerplate is filtered, and already-shown products are suppressed across turns. A final in-list reranker combines original rank with a catalog-only popularity signal based on review count discounted by average rating quality.

The Agent asks for the next undisclosed preference through the allowed `other` clarification channel while continuing to recommend products. Explicit intent-override language resets shown-product eligibility so the new request can be served immediately.

## Technology used

- Python 3.11
- SQLite FTS5 / BM25
- Standard-library JSON, regex, math, and session-state structures
- Official frozen Amazon Reviews 2023 Clothing, Shoes & Jewelry catalog
- Deterministic local evaluator and controlled ablation tooling

The final runtime has no third-party Python dependency, external API, model download, or network requirement.

## Key innovations

1. **Conversation-aware lexical retrieval:** multi-turn memory provides most of the recall gain over the stateless baseline.
2. **Recommend-and-clarify interaction:** every turn both explores products and asks for another preference, improving time-to-hit.
3. **Cross-turn diversification:** unseen candidates are prioritized instead of repeating the same Top 10.
4. **Override-aware recovery:** explicit intent changes clear prior recommendation suppression.
5. **Quality-adjusted reranking:** review popularity is discounted by rating quality and is applied only inside the selected Top 10, preserving recall membership.
6. **Deployment-driven architecture selection:** a dense BLaIR experiment was retained as an ablation, but the final system removes it after measuring the score/resource trade-off.

## Results

All numbers below are measured on the released 200-session public evaluation set; no private score is claimed.

| System | HitRate@10 | MRR | MTTC | TechnicalScore |
|---|---:|---:|---:|---:|
| Official BM25 baseline | 0.125 | 0.068034 | 9.810 | 0.106710 |
| Final Lightweight | 0.990 | 0.763982 | 2.710 | 0.889995 |

The final system also reaches `0.8290` efficiency.

## Engineering trade-off

The best dense experiment scored `0.894579`, used about `1,286 MB` peak RAM, took about `77.8 seconds` for the public evaluator, and required approximately `626 MB` of dense assets. The final lightweight Agent scores `0.889995`, uses about `338 MB`, completes the same run in about `32.6 seconds`, and requires zero dense assets.

I chose the lightweight version because the `0.004584` score difference did not change public HitRate@10, while removing major CPU, memory, package-size, offline reproducibility, and delivery risks.

## Challenges

The hardest challenge was improving vague Browsing sessions without damaging the high lexical precision of Buying queries. Dense retrieval increased semantic recall in early experiments but often pushed strong BM25 results down the ranking. Active clarification delivered the largest later gain, yet it had to be balanced against MTTC. Another challenge was preventing old recommendations and no-information replies from polluting later turns, especially during intent overrides.

The final packaging stage also required proving that the selected Agent could run from a clean Python environment without cached models, API credentials, or accidental dependencies on evaluator results.

## What I learned

I learned that a conversational product Agent does not need to begin with a large model. State, clarification strategy, retrieval discipline, and controlled experimentation can create a much larger improvement than adding semantic retrieval alone. I also learned to treat deployment constraints as part of model quality: a slightly higher public metric is not automatically the best final system if it adds hundreds of megabytes and uncertain delivery behavior.

## What's next

Future work would focus on recovering the remaining MRR gap with a lightweight catalog-only reranker, replacing broad `other` clarification with a robust information-gain policy, and representing overrides with structured constraint state. These improvements would be tested with the same single-factor ablation process and without relying on public-session-specific rules.

## Team contribution

**Solo participant.** I completed the architecture, implementation, experiments, evaluation, packaging, documentation, and demo.
