"""
A simple test service for testing the Dashboard's monitoring feature.

Start:
    python examples/test_service.py [port]
    (default port 9000)

Endpoints:
    GET /health   -> 200 OK (when healthy), or 503 (when simulating failure)
    GET /toggle   -> toggle healthy/failed state, returns current state
    GET /slow     -> delays 3 seconds before responding, useful for testing timeouts (timeout_sec)
    GET /info     -> returns service information and list of endpoints

Use these when adding a service in the Dashboard:
    check_type = http
    target      = http://127.0.0.1:9000/health
    expected_status = 200

    check_type = tcp
    target      = 127.0.0.1:9000
"""

import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

state = {"healthy": True}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode("utf-8"))

    def do_GET(self) -> None:
        if self.path == "/health":
            if state["healthy"]:
                self._send(200, "OK")
            else:
                self._send(503, "SIMULATED DOWN")
        elif self.path == "/toggle":
            state["healthy"] = not state["healthy"]
            self._send(200, f"healthy={state['healthy']}")
        elif self.path == "/slow":
            import time

            time.sleep(3)
            self._send(200, "slow OK")
        elif self.path == "/info":
            import datetime

            info = (
                "Test Service Info\n"
                "=================\n"
                f"healthy={state['healthy']}\n"
                f"current_datetime={datetime.datetime.now()}\n"
                "endpoints:\n"
                "  GET /health  - health check (200 OK or 503 SIMULATED DOWN)\n"
                "  GET /toggle  - toggle healthy/failed state\n"
                "  GET /slow    - delays 3 seconds (timeout test)\n"
                "  GET /info    - this information\n"
            )
            self._send(200, info)
        else:
            self._send(404, "not found")

    def log_message(self, fmt: str, *args) -> None:
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 9000
    server = HTTPServer(("127.0.0.1", port), Handler)
    print(f"Test service started at http://127.0.0.1:{port}")
    print(f"  Health check: http://127.0.0.1:{port}/health")
    print(f"  Toggle failure: http://127.0.0.1:{port}/toggle")
    print(f"  Simulated timeout: http://127.0.0.1:{port}/slow")
    print(f"  Service info: http://127.0.0.1:{port}/info")
    server.serve_forever()
