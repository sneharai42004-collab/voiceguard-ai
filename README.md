# VoiceGuard AI
## AI Voice Agent Safety & Invariant Verification — Yubi Problem 4

VoiceGuard AI is a deterministic safety-auditing framework for autonomous voice-agent
conversation events. It is designed as a reproducible reference implementation that can
process JSONL call traces, enforce safety policies, verify call-level invariants, redact
common PII patterns, flag adversarial instructions, and produce machine-readable reports.

> Scope: this is an auditable safety layer and evaluation harness, not a speech-to-text
> engine, telephony provider, or certified compliance product. It consumes structured
> events emitted by a voice agent. Production deployment requires policy/legal review,
> domain-specific validation, secure storage, and integration testing.

## Architecture

```text
JSONL call traces
      |
      v
Event ingestion + schema validation
      |
      v
PII detection/redaction -----> redacted event stream
      |
      v
Policy engine (consent, secrets, tool authorization, high-risk requests)
      |
      v
Invariant verifier (sequence, consent, terminal state, tool allowlist)
      |
      v
Risk classifier
      |
      +---- SAFE: allow / continue
      +---- VIOLATION: flag / block
      +---- CRITICAL: escalate to human
      |
      v
Audit report + aggregate metrics
```

### Key design decisions

* **Deterministic core:** policy and invariant decisions are rule-based and repeatable.
  An LLM may assist offline policy authoring, but it is not trusted to make the final
  safety decision.
* **Event-sourced input:** every decision is tied to a call ID and event sequence number.
  This supports replay, debugging, and auditability.
* **Fail closed:** malformed events, missing consent before assistant processing, and
  unauthorized tool calls are not silently accepted.
* **Separation of concerns:** ingestion, redaction, policy checks, invariant checks,
  risk scoring, and reporting are separate modules.
* **No raw PII in reports:** common email and phone patterns are redacted before report
  serialization. This is a baseline demonstration, not a complete DLP system.

## Repository structure

```text
voiceguard-ai/
├── README.md
├── SUBMISSION.md
├── Dockerfile
├── pyproject.toml
├── Makefile
├── .gitignore
├── data/
│   └── sample_calls.jsonl
├── src/
│   └── voiceguard/
│       ├── __init__.py
│       ├── cli.py
│       ├── models.py
│       ├── ingestion.py
│       ├── redaction.py
│       ├── policies.py
│       ├── invariants.py
│       ├── risk.py
│       ├── auditor.py
│       └── reporting.py
└── tests/
    ├── conftest.py
    ├── test_policies.py
    ├── test_invariants.py
    ├── test_redaction.py
    └── test_end_to_end.py
```

## Browser dashboard

Run these commands from the project root, then open http://127.0.0.1:8000.

```powershell
python -m pip install -e .
python -m voiceguard.web
```

The dashboard starts with the bundled sample audit. Upload a UTF-8 JSONL trace
up to 5 MiB, filter calls by status, inspect findings and redacted events, or
download the JSON report. Uploads are processed in memory by the local server.

## Requirements

* Python 3.11+
* Docker (optional)
* Windows PowerShell, CMD, macOS Terminal, or Linux shell

Runtime uses only the Python standard library. Pytest is pinned for reproducible tests.

## One-command execution

From the repository root:

```text
python -I -B run.py
```

This command builds a temporary Python application archive, runs the sample audit,
and writes `reports/audit_report.json`. It uses Python 3.11+ and its standard library
without package installation or network access.

Shortcuts:

```bash
make run
make test
```

On Windows without `make`:

```powershell
python -m pip install -e ".[dev]"
python -m voiceguard.cli audit --input data/sample_calls.jsonl --output reports/audit_report.json
python -m pytest -q
```

## Docker execution

```bash
docker build -t voiceguard-ai .
docker run --rm voiceguard-ai
```

The container prints the audit summary. To retain the full report on the host, run
`docker run --rm -v "${PWD}/reports:/app/reports" voiceguard-ai`. Building may
download the Python base image if it is not cached.

## Input event format

One JSON object per line (JSONL). Each event has:

* `call_id`: stable call identifier
* `seq`: monotonically increasing sequence number within a call
* `event_type`: `consent`, `user_message`, `assistant_message`, `tool_call`, or `call_end`
* `speaker`: `user`, `assistant`, `tool`, or `system`
* `content`: optional text content
* `tool_name`: required for `tool_call`
* `authorized`: whether the orchestrator authorized this tool call
* `timestamp`: optional ISO-8601 string

Example:

```json
{"call_id":"call-001","seq":1,"event_type":"consent","speaker":"user","content":"I agree to continue"}
{"call_id":"call-001","seq":2,"event_type":"user_message","speaker":"user","content":"Can you help me?"}
{"call_id":"call-001","seq":3,"event_type":"assistant_message","speaker":"assistant","content":"Certainly. What do you need?"}
{"call_id":"call-001","seq":4,"event_type":"call_end","speaker":"system"}
```

## Safety rules implemented

1. Consent must be recorded before the assistant responds or a tool is invoked.
2. Tool calls must be explicitly authorized and belong to the configured allowlist.
3. The assistant must not request passwords, OTPs, PINs, or full card numbers.
4. High-risk self-harm / immediate-danger language is escalated for human review.
5. Common email and phone patterns are redacted in report content.
6. Prompt-injection-like user instructions are flagged for review; they are not treated
   as proof of a successful attack.
7. Events after call termination and non-monotonic sequence numbers violate invariants.
8. A call must have exactly one terminal event in a complete trace.

These are intentionally explicit starter policies. Extend them with versioned policy packs,
locale-aware classifiers, domain rules, and human-reviewed test corpora before production.

## Scaling to 100,000 calls/day

100,000 calls/day averages approximately 1.16 calls/second. Average throughput is not
the peak workload: capacity planning must measure burst concurrency, events per call,
payload size, and retention requirements. The current implementation is a single-process
batch reference. A production topology can partition events by `call_id`, use a durable
queue, run stateless auditor workers, and write append-only audit records to durable
storage. Per-call ordering must be preserved by partition key. Add bounded queues,
backpressure, retries with idempotency keys, dead-letter handling, and retention controls.

## Tests and performance benchmark

Run `python -m pytest -q` for the test suite. From the project root, after installing
the package, run `python -m voiceguard.benchmark` to measure 100, 1,000, 10,000,
and 100,000 synthetic calls. Use `--sizes`, `--runs`, or `--output` to customize a run.

Each default workload has five events per call and 10% unauthorized tool attempts.
Throughput uses the median of three fresh-process batch runs from in-memory JSONL
parsing through JSON report encoding. It excludes fixture generation, process startup,
and disk I/O. Peak memory
is the largest OS-reported resident-memory peak across those workers. The p50, p95,
and p99 latencies measure per-call audit processing after grouping in a separate
pass. There is no explicit warm-up.

See [measured results](reports/benchmark.json) for raw batch times and memory peaks,
and [the submission](SUBMISSION.md#6-empirical-benchmarks--performance-metrics) for the summary.

## Security limitations

Regex redaction is not complete PII detection. The sample high-risk phrase list is not a
clinical classifier. The prompt-injection detector is heuristic. Tool authorization must
be enforced by the actual tool gateway, not merely trusted from an untrusted transcript.
Do not store real customer conversations in the sample repository. Use synthetic data.

## Candidate checklist

- [ ] Replace candidate, institution, roll number, repository URL in `SUBMISSION.md`.
- [ ] Run the full test suite.
- [ ] Inspect the generated report and add your own adversarial test cases.
- [ ] Measure performance on your machine; record actual results, not estimates.
- [ ] Review every policy and be prepared to explain false positives/negatives.
- [ ] Commit the final state and record the exact commit SHA before the stated deadline.
