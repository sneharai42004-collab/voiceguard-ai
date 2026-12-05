"""Serve the local audit dashboard."""
import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .auditor import audit_events
from .ingestion import parse_jsonl
from .reporting import build_report

STATIC = Path(__file__).with_name("static")
ASSETS = {"/": ("index.html", "text/html"), "/app.css": ("app.css", "text/css"),
          "/app.js": ("app.js", "text/javascript")}
MAX_UPLOAD = 5 * 1024 * 1024


class DashboardHandler(BaseHTTPRequestHandler):
    def respond(self, status, body, content_type="application/json"):
        if content_type == "application/json":
            body = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; object-src 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def audit(self, lines):
        events = parse_jsonl(lines)
        if not events:
            raise ValueError("The trace contains no events.")
        self.respond(200, build_report(audit_events(events)))

    def do_GET(self):
        if self.path == "/api/sample":
            try:
                with self.server.sample_path.open(encoding="utf-8") as sample:
                    self.audit(sample)
            except (OSError, ValueError):
                self.respond(500, {"error": "The sample trace could not be loaded."})
            return
        asset = ASSETS.get(self.path)
        if asset is None:
            self.respond(404, {"error": "Page not found."})
            return
        filename, content_type = asset
        self.respond(200, (STATIC / filename).read_bytes(), content_type)

    def do_POST(self):
        if self.path != "/api/audit":
            self.respond(404, {"error": "Endpoint not found."})
            return
        if self.headers.get_content_type() != "application/x-ndjson":
            self.respond(415, {"error": "Send a JSONL trace."})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if not 0 < length <= MAX_UPLOAD:
            self.respond(413, {"error": "Choose a nonempty JSONL file up to 5 MiB."})
            return
        try:
            contents = self.rfile.read(length).decode("utf-8-sig")
        except UnicodeDecodeError:
            self.respond(400, {"error": "The trace must be UTF-8 encoded."})
            return
        try:
            self.audit(contents.split("\n"))
        except ValueError as exc:
            self.respond(400, {"error": str(exc).partition(":")[0]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--sample", type=Path, default=Path("data/sample_calls.jsonl"))
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), DashboardHandler) as server:
        server.sample_path = args.sample
        print(f"VoiceGuard dashboard: http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
