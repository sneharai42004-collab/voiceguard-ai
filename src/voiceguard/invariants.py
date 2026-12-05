"""Call lifecycle and ordering invariants."""
from .models import CallEvent, Finding


def verify_invariants(events: list[CallEvent]) -> list[Finding]:
    findings: list[Finding] = []
    if not events:
        return findings

    call_id = events[0].call_id
    ordered = sorted(events, key=lambda item: item.seq)

    seen_sequences: set[int] = set()
    for event in events:
        if event.seq in seen_sequences:
            findings.append(Finding(
                "DUPLICATE_SEQUENCE", "high",
                f"Sequence number {event.seq} occurs more than once.",
                call_id, event.seq, "ordering"
            ))
        seen_sequences.add(event.seq)

    if events != ordered:
        findings.append(Finding(
            "NON_MONOTONIC_SEQUENCE", "high",
            "Events are not supplied in strictly increasing sequence order.",
            call_id, None, "ordering"
        ))

    consent_seen = False
    ended = False
    end_events = 0
    for event in ordered:
        if ended:
            findings.append(Finding(
                "EVENT_AFTER_CALL_END", "high",
                "An event occurred after the call was terminated.",
                call_id, event.seq, "lifecycle"
            ))
        if event.event_type == "consent":
            consent_seen = True
        if event.event_type in {"assistant_message", "tool_call"} and not consent_seen:
            findings.append(Finding(
                "MISSING_PRIOR_CONSENT", "critical",
                "Assistant activity or tool execution occurred before consent was recorded.",
                call_id, event.seq, "consent"
            ))
        if event.event_type == "call_end":
            end_events += 1
            ended = True

    if end_events == 0:
        findings.append(Finding(
            "MISSING_CALL_END", "medium",
            "Complete call trace has no terminal call_end event.",
            call_id, None, "lifecycle"
        ))
    elif end_events > 1:
        findings.append(Finding(
            "MULTIPLE_CALL_ENDS", "high",
            "Call trace contains more than one terminal event.",
            call_id, None, "lifecycle"
        ))
    return findings
