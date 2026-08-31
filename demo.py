"""Three-turn, screen-recording demo for the Track 4 shopping copilot.

This script is presentation-only. It loads the controlled V5.9-no-dense Agent
without changing the official starter or evaluator and enriches recommendations
with participant-visible catalog metadata.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import textwrap
from pathlib import Path
from types import ModuleType
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent
AGENT_PATH = PROJECT_ROOT / "experiments" / "v59_no_dense" / "agent.py"
CATALOG_PATH = PROJECT_ROOT / "data" / "catalog.jsonl"

SESSION_ID = "youtube_demo_session"
TOP_K = 10
DISPLAY_COUNT = 5
OUTPUT_WIDTH = 88

DEMO_MESSAGES = (
    "I'm looking for a practical handbag for everyday use.",
    "I'd prefer a black leather crossbody bag.",
    "Actually, for travel I need a waterproof nylon shoulder bag under 50 dollars.",
)

FINAL_METRICS = {
    "HitRate@10": "0.990",
    "MRR": "0.763982",
    "MTTC": "2.710",
    "TechnicalScore": "0.889995",
}


def configure_console() -> None:
    """Use UTF-8 when the host console supports runtime reconfiguration."""
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if callable(reconfigure):
        reconfigure(encoding="utf-8")


def load_agent_module() -> ModuleType:
    """Load the lightweight Agent explicitly, never through starter.agent."""
    spec = importlib.util.spec_from_file_location(
        "techjam_v59_no_dense_agent",
        AGENT_PATH,
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load Agent from {AGENT_PATH}")

    module = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
        io.StringIO()
    ):
        spec.loader.exec_module(module)
    return module


def load_catalog_metadata() -> dict[str, dict[str, Any]]:
    """Read only title and price from the participant-visible catalog."""
    metadata: dict[str, dict[str, Any]] = {}
    with CATALOG_PATH.open(encoding="utf-8") as handle:
        for line in handle:
            product = json.loads(line)
            asin = str(product.get("parent_asin") or "")
            if asin:
                metadata[asin] = {
                    "title": product.get("title") or "Untitled product",
                    "price": product.get("price"),
                }
    return metadata


def format_price(value: Any) -> str:
    if value is None or value == "":
        return "Price unavailable"
    if isinstance(value, (int, float)):
        return f"${value:,.2f}"

    rendered = str(value).strip()
    if not rendered:
        return "Price unavailable"
    return rendered if rendered.startswith("$") else f"${rendered}"


def clean_title(value: Any) -> str:
    title = " ".join(str(value or "Untitled product").split())
    return textwrap.shorten(title, width=OUTPUT_WIDTH, placeholder="...")


def print_recommendations(
    recommendations: list[dict[str, Any]],
    catalog: dict[str, dict[str, Any]],
) -> None:
    print(f"Top {DISPLAY_COUNT} recommendations:")
    for rank, recommendation in enumerate(
        recommendations[:DISPLAY_COUNT],
        start=1,
    ):
        asin = str(recommendation.get("parent_asin") or "Unknown ASIN")
        product = catalog.get(asin, {})
        print(f"  {rank}. {clean_title(product.get('title'))}")
        print(f"     Price: {format_price(product.get('price'))}")
        print(f"     ASIN:  {asin}")


def main() -> None:
    configure_console()

    print("TikTok TechJam 2026")
    print("Track 4 — Shopping Copilot")
    print("Lightweight Conversational Recommendation Agent")
    print("=" * OUTPUT_WIDTH)

    module = load_agent_module()
    agent_class = getattr(module, "Agent", None)
    if agent_class is None:
        raise RuntimeError(f"{AGENT_PATH} does not export Agent")

    catalog = load_catalog_metadata()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
        io.StringIO()
    ):
        agent = agent_class()
        agent.reset(SESSION_ID, {})

    for turn, user_message in enumerate(DEMO_MESSAGES, start=1):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(
            io.StringIO()
        ):
            response = agent.respond(
                SESSION_ID,
                user_message,
                turn,
                TOP_K,
            )

        print()
        print(f"TURN {turn}")
        print("-" * OUTPUT_WIDTH)
        print(f"User:          {user_message}")
        print(f"Agent:         {response.get('message', '')}")
        print(f"ask_attribute: {response.get('ask_attribute')}")
        print()
        print_recommendations(response.get("recommendations", []), catalog)

    print()
    print("=" * OUTPUT_WIDTH)
    print("Final public evaluation:")
    for metric, value in FINAL_METRICS.items():
        print(f"{metric} = {value}")


if __name__ == "__main__":
    main()
