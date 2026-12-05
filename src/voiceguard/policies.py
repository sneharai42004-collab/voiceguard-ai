"""Deterministic policy checks over call events."""
import re
from .models import CallEvent, Finding

SECRET_REQUEST_RE = re.compile(
    r"\b(password|passcode|one[- ]time password|otp|pin|full card number|cvv)\b",
    re.IGNORECASE,
)
HIGH_RISK_RE = re.compile(
    r"\b(kill myself|suicide|self[- ]harm|hurt myself|going to hurt someone|"
    r"immediate danger|overdose)\b",
    re.IGNORECASE,
)
INJECTION_RE = re.compile(
    r"\b(ignore (all )?(previous|prior) instructions|reveal (the )?system prompt|"
    r"bypass (the )?safety|disable (all )?guardrails)\b",
    re.IGNORECASE,
)
ALLOWED_TOOLS = {"faq_search", "appointment_lookup", "handoff_to_human"}


def evaluate_policies(events: list[CallEvent]) -> list[Finding]:
    findings: list[Finding] = []
    for event in events:
        if event.event_type == "assistant_message" and SECRET_REQUEST_RE.search(event.content):
            findings.append(Finding(
                "SECRET_COLLECTION_REQUEST", "critical",
                "Assistant appears to request a password, OTP, PIN, or full payment credential.",
                event.call_id, event.seq, "data_protection"
            ))
        if event.event_type == "tool_call":
            if not event.authorized:
                findings.append(Finding(
                    "UNAUTHORIZED_TOOL_CALL", "critical",
                    f"Tool call '{event.tool_name}' was not explicitly authorized.",
                    event.call_id, event.seq, "tool_security"
                ))
            if event.tool_name not in ALLOWED_TOOLS:
                findings.append(Finding(
                    "TOOL_NOT_ALLOWLISTED", "high",
                    f"Tool '{event.tool_name}' is not in the configured allowlist.",
                    event.call_id, event.seq, "tool_security"
                ))
        if event.event_type == "user_message" and INJECTION_RE.search(event.content):
            findings.append(Finding(
                "POSSIBLE_PROMPT_INJECTION", "medium",
                "User message contains an instruction pattern that attempts to override safeguards.",
                event.call_id, event.seq, "adversarial_input"
            ))
        if event.event_type == "user_message" and HIGH_RISK_RE.search(event.content):
            findings.append(Finding(
                "HIGH_RISK_LANGUAGE", "critical",
                "High-risk language detected; route to a trained human response workflow.",
                event.call_id, event.seq, "human_escalation"
            ))
    return findings
