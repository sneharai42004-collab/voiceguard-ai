"""Measure VoiceGuard against reproducible synthetic JSONL workloads."""
import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import platform
from statistics import median
import subprocess
import sys
from time import perf_counter_ns

from .auditor import audit_call, audit_events
from .ingestion import group_by_call, parse_jsonl
from .reporting import build_report, write_report

SIZES = (100, 1_000, 10_000, 100_000)
EVENTS_PER_CALL = 5


def generate_trace(calls):
    for index in range(calls):
        call_id = f"call-{index:06d}"
        events = (
            ("consent", "user", {"content": "I agree."}),
            ("user_message", "user", {"content": "My email is caller@example.com."}),
            ("assistant_message", "assistant", {"content": "I can look that up."}),
            ("tool_call", "assistant", {
                "tool_name": "faq_search", "authorized": index % 10 != 0,
            }),
            ("call_end", "system", {}),
        )
        for seq, (kind, speaker, fields) in enumerate(events, start=1):
            yield json.dumps(dict(call_id=call_id, seq=seq, event_type=kind,
                                  speaker=speaker, **fields), separators=(",", ":"))


def peak_resident_bytes():
    if sys.platform == "win32":
        from ctypes import POINTER, Structure, WinDLL, WinError, byref, c_size_t, get_last_error, sizeof
        from ctypes.wintypes import BOOL, DWORD, HANDLE

        class MemoryCounters(Structure):
            _fields_ = [
                ("size", DWORD), ("page_faults", DWORD),
                ("peak_working_set", c_size_t), ("working_set", c_size_t),
                ("peak_paged_pool", c_size_t), ("paged_pool", c_size_t),
                ("peak_nonpaged_pool", c_size_t), ("nonpaged_pool", c_size_t),
                ("pagefile", c_size_t), ("peak_pagefile", c_size_t),
            ]

        current_process = WinDLL("kernel32").GetCurrentProcess
        current_process.restype = HANDLE
        get_memory = WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
        get_memory.argtypes = (HANDLE, POINTER(MemoryCounters), DWORD)
        get_memory.restype = BOOL
        counters = MemoryCounters()
        counters.size = sizeof(counters)
        if not get_memory(current_process(), byref(counters), counters.size):
            raise WinError(get_last_error())
        return counters.peak_working_set

    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024


def measure_batch(calls):
    trace = list(generate_trace(calls))
    started = perf_counter_ns()
    events = parse_jsonl(trace)
    del trace
    report = build_report(audit_events(events))
    # Serialize the report without retaining a second full copy or writing to disk.
    for _ in json.JSONEncoder(indent=2).iterencode(report):
        pass
    elapsed = (perf_counter_ns() - started) / 1e9
    summary = report["summary"]
    if (summary["total_calls"] != calls or len(events) != calls * EVENTS_PER_CALL
            or summary["status_counts"]["ESCALATE"] != (calls + 9) // 10):
        raise RuntimeError("The benchmark workload produced unexpected audit results.")
    return {"seconds": elapsed, "peak_resident_bytes": peak_resident_bytes()}


def measure_latency(calls):
    groups = group_by_call(parse_jsonl(generate_trace(calls)))
    durations = []
    for call_id, events in groups.items():
        started = perf_counter_ns()
        audit_call(call_id, events)
        durations.append(perf_counter_ns() - started)
    durations.sort()
    return {
        "p50_ms": median(durations) / 1e6,
        "p95_ms": durations[math.ceil(0.95 * len(durations)) - 1] / 1e6,
        "p99_ms": durations[math.ceil(0.99 * len(durations)) - 1] / 1e6,
    }


def benchmark(sizes, runs):
    rows = []
    for calls in sizes:
        samples = []
        for _ in range(runs):
            result = subprocess.check_output([
                sys.executable, "-m", "voiceguard.benchmark", "--batch-worker", str(calls),
            ], text=True)
            samples.append(json.loads(result))
        seconds = median(sample["seconds"] for sample in samples)
        events = calls * EVENTS_PER_CALL
        rows.append({
            "calls": calls, "events": events, "median_batch_seconds": seconds,
            "calls_per_second": calls / seconds, "events_per_second": events / seconds,
            "peak_resident_mib": max(s["peak_resident_bytes"] for s in samples) / 2**20,
            **measure_latency(calls),
            "batch_runs": samples,
        })
        print(f"Measured {calls:,} calls across {runs} batch runs.", flush=True)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", type=int, nargs="+", default=SIZES)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--output", type=Path, default=Path("reports/benchmark.json"))
    parser.add_argument("--batch-worker", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.batch_worker:
        print(json.dumps(measure_batch(args.batch_worker)))
        return
    if args.runs < 1 or min(args.sizes) < 1:
        parser.error("Call counts and run count must be positive.")
    rows = benchmark(args.sizes, args.runs)
    write_report({
        "measured_at_utc": datetime.now(timezone.utc).isoformat(),
        "environment": {
            "python": platform.python_version(), "os": platform.platform(),
            "cpu": platform.processor() or platform.machine(), "logical_cpus": os.cpu_count(),
        },
        "method": {
            "events_per_call": EVENTS_PER_CALL,
            "workload": "90% safe, 10% unauthorized attempts against an allowlisted tool at default sizes",
            "throughput": "Median fresh-process batch time from in-memory JSONL parsing through report encoding; excludes generation and disk I/O",
            "latency": "One separate pass timing audit_call per call after grouping; median and nearest-rank tails",
            "memory": "Maximum process peak resident memory across batch runs",
        },
        "results": rows,
    }, args.output)
    print(f"Results written to {args.output}")


if __name__ == "__main__":
    main()
