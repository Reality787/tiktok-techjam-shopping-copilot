"""Benchmark one currently installed starter Agent with the official simulator."""

from __future__ import annotations

import argparse
import ctypes
import importlib
import json
import os
import statistics
import sys
import time
from pathlib import Path
from typing import Any


MIB = 1024 * 1024
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))


class ProcessMemoryCounters(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong),
        ("PageFaultCount", ctypes.c_ulong),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
        ("PrivateUsage", ctypes.c_size_t),
    ]


def process_memory() -> dict[str, float | str | None]:
    if os.name != "nt":
        return {
            "method": "unavailable_non_windows",
            "peak_working_set_mib": None,
            "working_set_mib": None,
            "private_usage_mib": None,
        }
    counters = ProcessMemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    psapi.GetProcessMemoryInfo.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ProcessMemoryCounters),
        ctypes.c_ulong,
    ]
    psapi.GetProcessMemoryInfo.restype = ctypes.c_int
    handle = kernel32.GetCurrentProcess()
    if not psapi.GetProcessMemoryInfo(
        handle, ctypes.byref(counters), ctypes.sizeof(counters)
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    return {
        "method": "Windows GetProcessMemoryInfo",
        "peak_working_set_mib": round(counters.PeakWorkingSetSize / MIB, 3),
        "working_set_mib": round(counters.WorkingSetSize / MIB, 3),
        "private_usage_mib": round(counters.PrivateUsage / MIB, 3),
    }


def percentile(values: list[float], quantile: float) -> float:
    ordered = sorted(values)
    if not ordered:
        raise ValueError("Cannot calculate percentile of an empty list")
    position = (len(ordered) - 1) * quantile
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


class TimedAgent:
    def __init__(self, agent: Any) -> None:
        self.agent = agent
        self.respond_seconds: list[float] = []

    def reset(self, session_id: str, user_profile: dict[str, Any]) -> None:
        self.agent.reset(session_id, user_profile)

    def respond(
        self, session_id: str, user_message: str, turn: int, top_k: int
    ) -> dict[str, Any]:
        started = time.perf_counter()
        response = self.agent.respond(session_id, user_message, turn, top_k)
        self.respond_seconds.append(time.perf_counter() - started)
        return response


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark the installed starter Agent")
    parser.add_argument("--variant", required=True)
    parser.add_argument("--catalog", type=Path, default=Path("data/catalog.jsonl"))
    parser.add_argument("--dataset", type=Path, default=Path("data/public_set.jsonl"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    benchmark_started = time.perf_counter()
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"

    import_started = time.perf_counter()
    evaluator = importlib.import_module("evaluator.local_evaluator")
    module_import_seconds = time.perf_counter() - import_started

    data_started = time.perf_counter()
    samples = evaluator.load_jsonl(args.dataset)
    catalog_ids, categories, products = evaluator.catalog_index(args.catalog)
    data_load_seconds = time.perf_counter() - data_started

    init_started = time.perf_counter()
    underlying = evaluator.Agent(args.catalog)
    initialization_seconds = time.perf_counter() - init_started
    agent = TimedAgent(underlying)

    evaluation_started = time.perf_counter()
    evaluation_result = evaluator.evaluate(
        agent, samples, catalog_ids, categories, products
    )
    evaluation_seconds = time.perf_counter() - evaluation_started
    total_seconds = time.perf_counter() - benchmark_started

    latency_ms = [value * 1000.0 for value in agent.respond_seconds]
    torch_status: dict[str, Any]
    try:
        torch = sys.modules["torch"]
        torch_status = {
            "version": torch.__version__,
            "cuda_available": bool(torch.cuda.is_available()),
            "cuda_device_count": int(torch.cuda.device_count()),
        }
    except KeyError:
        torch_status = {"imported": False}

    payload = {
        "variant": args.variant,
        "cpu_only_controls": {
            "CUDA_VISIBLE_DEVICES": os.environ["CUDA_VISIBLE_DEVICES"],
            "torch": torch_status,
            "agent_device": str(getattr(underlying, "device", "no torch device")),
        },
        "timing_seconds": {
            "module_import": round(module_import_seconds, 6),
            "catalog_and_dataset_load": round(data_load_seconds, 6),
            "agent_initialization": round(initialization_seconds, 6),
            "import_plus_initialization": round(
                module_import_seconds + initialization_seconds, 6
            ),
            "instrumented_200_session_evaluation": round(evaluation_seconds, 6),
            "benchmark_process_total": round(total_seconds, 6),
        },
        "respond_latency_ms": {
            "call_count": len(latency_ms),
            "first": round(latency_ms[0], 6),
            "mean": round(statistics.fmean(latency_ms), 6),
            "p50": round(percentile(latency_ms, 0.50), 6),
            "p95": round(percentile(latency_ms, 0.95), 6),
            "max": round(max(latency_ms), 6),
        },
        "memory": process_memory(),
        "evaluation_metrics": {
            key: evaluation_result[key]
            for key in (
                "sample_count",
                "hit_rate_at_10",
                "mrr",
                "mttc",
                "efficiency",
                "recommended_technical_score",
            )
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
