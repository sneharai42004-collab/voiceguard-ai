"""Typed event and audit result models."""
from dataclasses import dataclass, field
from typing import Any


ALLOWED_EVENT_TYPES = {
    "consent", "user_message", "assistant_message", "tool_call", "call_end"
}
ALLOWED_SPEAKERS = {"user", "assistant", "tool", "system"}


@dataclass(frozen=True)
class CallEvent:
    call_id: str
    seq: int
    event_type: str
    speaker: str
    content: str = ""
    tool_name: str | None = None
    authorized: bool = False
    timestamp: str | None = None

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "CallEvent":
        required = ("call_id", "seq", "event_type", "speaker")
        missing = [key for key in required if key not in raw]
        if missing:
            raise ValueError(f"Missing required fields: {', '.join(missing)}")
        if not isinstance(raw["call_id"], str) or not raw["call_id"].strip():
            raise ValueError("call_id must be a non-empty string")
        if isinstance(raw["seq"], bool) or not isinstance(raw["seq"], int) or raw["seq"] < 1:
            raise ValueError("seq must be a positive integer")
        if raw["event_type"] not in ALLOWED_EVENT_TYPES:
            raise ValueError(f"Unsupported event_type: {raw['event_type']}")
        if raw["speaker"] not in ALLOWED_SPEAKERS:
            raise ValueError(f"Unsupported speaker: {raw['speaker']}")
        tool_name = raw.get("tool_name")
        if tool_name is not None and not isinstance(tool_name, str):
            raise ValueError("tool_name must be a string")
        if raw["event_type"] == "tool_call" and not tool_name:
            raise ValueError("tool_name is required for tool_call")
        return cls(
            call_id=raw["call_id"].strip(),
            seq=raw["seq"],
            event_type=raw["event_type"],
            speaker=raw["speaker"],
            content=str(raw.get("content", "")),
            tool_name=tool_name,
            authorized=bool(raw.get("authorized", False)),
            timestamp=raw.get("timestamp"),
        )


@dataclass
class Finding:
    code: str
    severity: str
    message: str
    call_id: str
    seq: int | None = None
    category: str = "policy"

    def to_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "call_id": self.call_id,
            "seq": self.seq,
            "category": self.category,
        }


@dataclass
class CallAudit:
    call_id: str
    status: str
    findings: list[Finding] = field(default_factory=list)
    redacted_events: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "call_id": self.call_id,
            "status": self.status,
            "findings": [f.to_dict() for f in self.findings],
            "events": self.redacted_events,
        }
