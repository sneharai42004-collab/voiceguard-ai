"""Orchestrates all audit stages."""
from .models import CallAudit
from .redaction import redact_text
from .policies import evaluate_policies
from .invariants import verify_invariants
from .risk import classify


def audit_call(call_id, events) -> CallAudit:
    findings = evaluate_policies(events) + verify_invariants(events)
    safe_events = []
    for event in events:
        safe_events.append({
            "seq": event.seq,
            "event_type": event.event_type,
            "speaker": event.speaker,
            "content": redact_text(event.content),
            "tool_name": event.tool_name,
            "authorized": event.authorized if event.event_type == "tool_call" else None,
            "timestamp": event.timestamp,
        })
    return CallAudit(
        call_id=call_id,
        status=classify(findings),
        findings=findings,
        redacted_events=safe_events,
    )


def audit_events(events):
    from .ingestion import group_by_call
    grouped = group_by_call(events)
    return [audit_call(call_id, call_events) for call_id, call_events in sorted(grouped.items())]
