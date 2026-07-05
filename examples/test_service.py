"""
簡易測試服務，供 Dashboard 監控功能測試用。

啟動：
    python examples/test_service.py [port]
    (預設 port 9000)

端點：
    GET /health   -> 200 OK（正常時），或 503（模擬故障時）
    GET /toggle   -> 切換正常/故障狀態，回傳目前狀態
    GET /slow     -> 延遲 3 秒才回應，可用來測試逾時 (timeout_sec)

在 Dashboard 新增服務時可用：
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
        else:
            self._send(404, "not found")

    def log_message(self, fmt: str, *args) -> None:
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 9000
    server = HTTPServer(("127.0.0.1", port), Handler)
    print(f"測試服務啟動於 http://127.0.0.1:{port}")
    print(f"  健康檢查: http://127.0.0.1:{port}/health")
    print(f"  切換故障: http://127.0.0.1:{port}/toggle")
    print(f"  模擬逾時: http://127.0.0.1:{port}/slow")
    server.serve_forever()
