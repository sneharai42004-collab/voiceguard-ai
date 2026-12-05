"""Stable JSON report serialization."""
import json
from pathlib import Path
from datetime import datetime, timezone


def build_report(call_audits):
    counts = {"SAFE": 0, "FLAG_FOR_REVIEW": 0, "BLOCK_OR_REVIEW": 0, "ESCALATE": 0}
    total_findings = 0
    for audit in call_audits:
        counts[audit.status] = counts.get(audit.status, 0) + 1
        total_findings += len(audit.findings)
    return {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": {
            "total_calls": len(call_audits),
            "total_findings": total_findings,
            "status_counts": counts,
        },
        "calls": [audit.to_dict() for audit in call_audits],
    }


def write_report(report, path: str | Path):
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(report, indent=2), encoding="utf-8")
