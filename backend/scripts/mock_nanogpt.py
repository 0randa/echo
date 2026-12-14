"""Loopback-only test double for fictional submissions. Run inside the backend container."""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer

_RESPONSE = json.dumps({
    "choices": [{"message": {"content": json.dumps({
        "humanised": "Back to back meetings leave me working late.",
        "theme": "work_stress",
    })}}],
}).encode()


class MockClassifier(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # No request logs, even for malformed requests.
        pass

    def do_POST(self):
        if self.path != "/v1/chat/completions":
            self.send_error(404)
            return
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(_RESPONSE)))
        self.end_headers()
        self.wfile.write(_RESPONSE)


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", 18081), MockClassifier) as server:
        server.serve_forever()
