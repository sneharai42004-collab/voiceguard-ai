FROM python:3.11.11-slim
WORKDIR /app
COPY src ./src
COPY data ./data
RUN python -m zipapp src -o voiceguard.pyz -m voiceguard.cli:main --compress
CMD ["python", "-I", "voiceguard.pyz", "audit", "--input", "data/sample_calls.jsonl", "--output", "reports/audit_report.json"]
