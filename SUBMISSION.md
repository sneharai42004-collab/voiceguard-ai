# Problem 4 – AI Voice Agent Safety & Invariant Verification

| Submission detail | Value |
| --- | --- |
| Candidate Name | Sneha Rai |
| Institution | Vellore Institute of Technology Bhopal | 
| Roll identifier | 23BAI10775 |
| GitHub repository | https://github.com/sneharai42004-collab/voiceguard-ai |
| Target commit | 612aee8e54a0f7e2a1932f77357972895ee745bd |

## 1. Problem Definition

VoiceGuard AI audits structured traces from autonomous voice agents for policy violations
and broken call lifecycle invariants. The design target is 100,000 calls per day.
Each finding identifies the call and, where applicable, the event that triggered it.

## 2. Solution Approach with Use Case

A voice-agent platform exports JSONL events. For example, if an assistant attempts an
allowlisted appointment lookup without authorization, VoiceGuard records a critical
finding against that event and marks the call `ESCALATE` for human review. The JSON
report preserves evidence for replay and redacts supported email and phone patterns
from transcript content.

## 3. User Interface Design

The CLI accepts input and output paths and prints counts by status. The local browser
dashboard runs a bundled sample or accepts a JSONL upload, filters calls by status,
shows findings and redacted events, and downloads the same JSON report.

From the project root, `python -I -B run.py` builds a temporary application archive
and audits the sample. A clean Windows source copy completed the command in 0.779
seconds and produced four calls and four findings. Docker execution remains unverified
because the verification machine lacked the Docker CLI.

## 4. System Architecture & Technical Approach

The CLI and dashboard share a Python standard-library audit pipeline. Ingestion validates
JSONL into typed events and groups them by call ID. Policy checks and the lifecycle
verifier produce structured findings. The highest severity determines the call status.
The report aggregates statuses and serializes findings alongside redacted event content.

## 5. Invariants, Concurrency & Edge Conditions

Assistant messages and tool calls require prior consent. Sequence numbers must be unique
and increasing in the supplied trace. A complete call has exactly one terminal event and
no subsequent events. Tools require explicit authorization and an allowlisted name.
Tests cover malformed JSONL, empty input, duplicate and post-terminal events, unknown
and unauthorized tools, a 50,000-event trace, report redaction, and isolation of
interleaved calls.

## 6. Empirical Benchmarks & Performance Metrics

| Calls | Events | Calls/s | Events/s | p50 ms | p95 ms | p99 ms | Peak MiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | 500 | 11,124 | 55,619 | 0.0122 | 0.0150 | 0.0243 | 19.12 |
| 1,000 | 5,000 | 8,805 | 44,026 | 0.0111 | 0.0124 | 0.0169 | 22.84 |
| 10,000 | 50,000 | 7,095 | 35,473 | 0.0116 | 0.0170 | 0.0474 | 58.86 |
| 100,000 | 500,000 | 7,019 | 35,097 | 0.0114 | 0.0161 | 0.0257 | 418.64 |

Measured on Windows with Python 3.11.0 and an Intel CPU with 12 logical processors.
Each synthetic call had five events. Ten percent included an unauthorized tool attempt.
Throughput uses median batch time across three fresh processes with no explicit warm-up.
The timed path parses in-memory JSONL, audits events, and encodes the report. It excludes
fixture generation and disk I/O. Latency
percentiles time individual audits after grouping in a separate pass. Memory is the
highest worker peak resident memory. The largest batch took 14.25 seconds median.
[Raw measurements](reports/benchmark.json)

## 7. Trade-Off Analysis & Scalability Limits

Batch JSONL simplifies replay. Each batch retains events and report data in memory, and
the largest measured workload peaked at 418.64 MiB. Pattern-based redaction and risk
rules can miss variants or flag benign text. Online auditing would require partitioning
by call ID, bounded per-call state, and idempotent writes. A production tool gateway
must enforce authorization before execution.

## 8. AI Assistance Audit Log

**Tools used** — OpenAI Codex in ChatGPT, PowerShell, Python, and pytest.

Codex initially implemented a benchmark that wrote synthetic traces and reports to
temporary files. It completed the three smaller workloads, then failed with
`OSError: [Errno 28] No space left on device` while generating the 100,000-call trace.
Codex changed the harness to parse synthetic JSONL from memory and encode the report
without saving it. The revised harness completed three batch runs at each size.
All reported results come from the revised method.
