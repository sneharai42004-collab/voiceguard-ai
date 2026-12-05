"""JSONL ingestion with line-aware validation."""
import json
from collections.abc import Iterable
from pathlib import Path

from .models import CallEvent


def parse_jsonl(lines: Iterable[str]) -> list[CallEvent]:
    events = []
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
            if not isinstance(raw, dict):
                raise ValueError("Each JSONL line must contain an object")
            events.append(CallEvent.from_dict(raw))
        except (ValueError, TypeError, RecursionError) as exc:
            raise ValueError(f"Invalid event at line {line_number}: {exc}") from exc
    return events


def load_jsonl(path: str | Path) -> list[CallEvent]:
    with Path(path).open("r", encoding="utf-8") as handle:
        return parse_jsonl(handle)


def group_by_call(events: list[CallEvent]) -> dict[str, list[CallEvent]]:
    grouped: dict[str, list[CallEvent]] = {}
    for event in events:
        grouped.setdefault(event.call_id, []).append(event)
    return grouped
