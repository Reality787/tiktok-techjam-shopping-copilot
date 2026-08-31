"""Run the unchanged official evaluator against submission/agent.py.

The released evaluator imports ``starter.agent``. This bridge injects the final
submission module only into the current Python process, leaving both the
official evaluator and starter files untouched on disk.
"""

from __future__ import annotations

import importlib.util
import os
import runpy
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SUBMISSION_AGENT = PROJECT_ROOT / "submission" / "agent.py"


def load_submission_as_starter() -> None:
    project_path = str(PROJECT_ROOT)
    if project_path not in sys.path:
        sys.path.insert(0, project_path)

    import starter

    spec = importlib.util.spec_from_file_location("starter.agent", SUBMISSION_AGENT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load final Agent from {SUBMISSION_AGENT}")

    module = importlib.util.module_from_spec(spec)
    sys.modules["starter.agent"] = module
    spec.loader.exec_module(module)
    starter.agent = module


def main() -> None:
    os.chdir(PROJECT_ROOT)
    load_submission_as_starter()
    runpy.run_module("evaluator.local_evaluator", run_name="__main__")


if __name__ == "__main__":
    main()
