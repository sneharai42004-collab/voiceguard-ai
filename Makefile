.PHONY: run test
run:
	python -m voiceguard.cli audit --input data/sample_calls.jsonl --output reports/audit_report.json

test:
	python -m pytest -q
