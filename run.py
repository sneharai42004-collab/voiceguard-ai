"""Build a self-contained VoiceGuard application and run the sample audit."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipapp import create_archive


def main():
    root = Path(__file__).resolve().parent
    with TemporaryDirectory(prefix="voiceguard-build-") as build_dir:
        app = Path(build_dir) / "voiceguard.pyz"
        create_archive(
            root / "src",
            target=app,
            main="voiceguard.cli:main",
            compressed=True,
            filter=lambda path: not any(
                part == "__pycache__" or part.endswith(".egg-info") for part in path.parts
            ),
        )
        return subprocess.call([
            sys.executable, "-I", str(app), "audit",
            "--input", "data/sample_calls.jsonl",
            "--output", "reports/audit_report.json",
        ], cwd=root)


if __name__ == "__main__":
    raise SystemExit(main())
