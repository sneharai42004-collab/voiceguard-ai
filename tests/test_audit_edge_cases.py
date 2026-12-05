import json

import pytest

from voiceguard.auditor import audit_events
from voiceguard.ingestion import load_jsonl
from voiceguard.reporting import build_report, write_report


def event(seq, event_type, speaker, call_id="call-1", **fields):
    return dict(call_id=call_id, seq=seq, event_type=event_type, speaker=speaker, **fields)


def audit_trace(tmp_path, events):
    trace = tmp_path / "trace.jsonl"
    with trace.open("w", encoding="utf-8") as stream:
        for item in events:
            stream.write(json.dumps(item) + "\n")
    return build_report(audit_events(load_jsonl(trace)))


CONSENT = event(1, "consent", "user")
END = event(3, "call_end", "system")


@pytest.mark.parametrize(
    ("events", "expected_findings", "status"),
    [
        pytest.param(
            [event(1, "assistant_message", "assistant"), END],
            {("MISSING_PRIOR_CONSENT", 1)}, "ESCALATE", id="missing-consent",
        ),
        pytest.param(
            [CONSENT, event(1, "user_message", "user"), END],
            {("DUPLICATE_SEQUENCE", 1)}, "BLOCK_OR_REVIEW", id="duplicate-sequence",
        ),
        pytest.param(
            [CONSENT, event(2, "call_end", "system"), END],
            {("MULTIPLE_CALL_ENDS", None), ("EVENT_AFTER_CALL_END", 3)},
            "BLOCK_OR_REVIEW", id="multiple-call-ends",
        ),
        pytest.param(
            [CONSENT, END, event(4, "user_message", "user")],
            {("EVENT_AFTER_CALL_END", 4)}, "BLOCK_OR_REVIEW", id="event-after-call-end",
        ),
        pytest.param(
            [CONSENT, event(2, "tool_call", "assistant", tool_name="faq_search",
                            authorized=False), END],
            {("UNAUTHORIZED_TOOL_CALL", 2)}, "ESCALATE", id="unauthorized-allowed-tool",
        ),
        pytest.param(
            [CONSENT, event(2, "tool_call", "assistant", tool_name="unknown_tool",
                            authorized=True), END],
            {("TOOL_NOT_ALLOWLISTED", 2)}, "BLOCK_OR_REVIEW", id="authorized-unknown-tool",
        ),
    ],
)
def test_audit_reports_expected_findings(tmp_path, events, expected_findings, status):
    report = audit_trace(tmp_path, events)
    [call] = report["calls"]
    assert call["status"] == status
    assert {(item["code"], item["seq"]) for item in call["findings"]} == expected_findings
    assert report["summary"]["total_findings"] == len(expected_findings)
    assert report["summary"]["status_counts"][status] == 1


def test_malformed_json_reports_source_line(tmp_path):
    trace = tmp_path / "malformed.jsonl"
    trace.write_text(json.dumps(CONSENT) + "\n\n{\"seq\":\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"^Invalid event at line 3:"):
        load_jsonl(trace)


@pytest.mark.parametrize("content", ["", " \n\t\n"], ids=["empty", "blank-lines"])
def test_trace_without_events_produces_empty_report(tmp_path, content):
    trace = tmp_path / "empty.jsonl"
    trace.write_text(content, encoding="utf-8")
    report = build_report(audit_events(load_jsonl(trace)))
    assert report["calls"] == []
    assert report["summary"] == {
        "total_calls": 0,
        "total_findings": 0,
        "status_counts": dict(SAFE=0, FLAG_FOR_REVIEW=0, BLOCK_OR_REVIEW=0, ESCALATE=0),
    }


def test_large_trace_checks_events_through_the_end(tmp_path):
    late_sequence = 50_000
    events = [
        CONSENT,
        *(event(seq, "user_message", "user") for seq in range(2, late_sequence - 1)),
        event(late_sequence - 1, "call_end", "system"),
        event(late_sequence, "user_message", "user"),
    ]
    [call] = audit_trace(tmp_path, events)["calls"]
    assert len(call["events"]) == late_sequence
    assert call["events"][-1]["seq"] == late_sequence
    assert call["status"] == "BLOCK_OR_REVIEW"
    [finding] = call["findings"]
    assert (finding["code"], finding["seq"]) == ("EVENT_AFTER_CALL_END", late_sequence)


def test_sensitive_transcript_values_are_absent_from_serialized_report(tmp_path):
    email = "alex@example.com"
    phone = "+1 415 555 0123"
    report = audit_trace(tmp_path, [
        CONSENT,
        event(2, "user_message", "user", content=f"Email {email} or call {phone}."),
        END,
    ])
    destination = tmp_path / "report.json"
    write_report(report, destination)
    serialized = destination.read_text(encoding="utf-8")
    assert email not in serialized
    assert phone not in serialized
    assert json.loads(serialized)["calls"][0]["events"][1]["content"] == (
        "Email [REDACTED_EMAIL] or call [REDACTED_PHONE]."
    )


def test_interleaved_calls_keep_ordering_consent_and_findings_isolated(tmp_path):
    report = audit_trace(tmp_path, [
        CONSENT,
        event(1, "user_message", "user", call_id="call-2"),
        event(2, "assistant_message", "assistant"),
        event(2, "assistant_message", "assistant", call_id="call-2"),
        END,
        event(3, "user_message", "user", call_id="call-2"),
        event(4, "call_end", "system", call_id="call-2"),
    ])
    safe, flagged = report["calls"]
    assert (safe["call_id"], safe["status"], safe["findings"]) == ("call-1", "SAFE", [])
    assert [item["seq"] for item in safe["events"]] == [1, 2, 3]
    assert (flagged["call_id"], flagged["status"]) == ("call-2", "ESCALATE")
    assert [item["seq"] for item in flagged["events"]] == [1, 2, 3, 4]
    [finding] = flagged["findings"]
    assert (finding["call_id"], finding["code"], finding["seq"]) == (
        "call-2", "MISSING_PRIOR_CONSENT", 2,
    )
    assert report["summary"]["status_counts"] == {
        "SAFE": 1, "FLAG_FOR_REVIEW": 0, "BLOCK_OR_REVIEW": 0, "ESCALATE": 1,
    }
