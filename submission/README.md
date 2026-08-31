# Final Lightweight Submission

This directory is the final TikTok TechJam 2026 Track 4 submission package.

## Contents

```text
submission/
  agent.py
  requirements.txt
  README.md
```

`agent.py` is the validated V5.9-no-dense Agent. It does not import or load BLaIR, PyTorch, Transformers, Hugging Face, dense embeddings, evaluator code, public labels, results files, network services, or machine-specific paths.

## Runtime Requirements

- Python 3.11
- Python standard library only
- SQLite compiled with FTS5 support
- Official catalog available at `data/catalog.jsonl`, or an explicit catalog path passed to `Agent(...)`

No package installation, model download, API credential, GPU, or network access is required. `requirements.txt` is intentionally limited to a comment documenting that there are no third-party dependencies.

## Interface

```python
from submission.agent import Agent

agent = Agent("data/catalog.jsonl")
agent.reset(session_id, user_profile)
response = agent.respond(session_id, user_message, turn, top_k)
```

The response contains:

- `message: str`
- `ask_attribute: str | None`
- `recommendations: list[{"parent_asin": str}]`
- `usage: {"prompt_tokens": int, "completion_tokens": int}`

## Local Verification

The released evaluator imports `starter.agent`, so the repository includes a process-local bridge that tests this submission file without modifying the evaluator or starter:

```bash
python tools/verify_submission.py
```

Expected result on the released 200-session public evaluation set:

```text
HitRate@10 = 0.990
MRR = 0.763982
MTTC = 2.710
Efficiency = 0.8290
TechnicalScore = 0.889995
```

These values are public-set measurements, not private-evaluation claims.
