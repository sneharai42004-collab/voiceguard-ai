"""Command-line interface."""
import argparse
import json
from .ingestion import load_jsonl
from .auditor import audit_events
from .reporting import build_report, write_report


def main():
    parser = argparse.ArgumentParser(prog="voiceguard", description="Audit voice-agent event traces.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    audit_parser = subparsers.add_parser("audit", help="Audit a JSONL event file")
    audit_parser.add_argument("--input", required=True, help="Input JSONL path")
    audit_parser.add_argument("--output", required=True, help="Output JSON report path")
    args = parser.parse_args()

    if args.command == "audit":
        events = load_jsonl(args.input)
        audits = audit_events(events)
        report = build_report(audits)
        write_report(report, args.output)
        print(json.dumps(report["summary"], indent=2))
        print(f"Report written to: {args.output}")


if __name__ == "__main__":
    main()
