import json
from pathlib import Path
from voiceguard.ingestion import load_jsonl
from voiceguard.auditor import audit_events
from voiceguard.reporting import build_report, write_report


def test_sample_data_produces_report(tmp_path):
    sample = Path(__file__).parents[1] / "data" / "sample_calls.jsonl"
    events = load_jsonl(sample)
    audits = audit_events(events)
    report = build_report(audits)
    output = tmp_path / "report.json"
    write_report(report, output)
    loaded = json.loads(output.read_text(encoding="utf-8"))
    assert loaded["summary"]["total_calls"] == 4
    assert loaded["summary"]["total_findings"] >= 3
    assert output.exists()
