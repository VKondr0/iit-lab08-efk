import json
import os
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import perf_counter
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


FLUENTD_URL = os.environ.get("FLUENTD_URL", "http://fluentd:8080/lab08.api")
ROUTES = {
    "/": (200, "INFO", "Opened the lab API"),
    "/demo/info": (200, "INFO", "Catalog opened"),
    "/demo/warn": (429, "WARN", "Demo request limit reached"),
    "/demo/error": (503, "ERROR", "Demo dependency unavailable"),
}


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        start = perf_counter()
        path = urlsplit(self.path).path
        if path == "/health":
            self.respond(200, {"status": "ok"})
            return
        status, level, message = ROUTES.get(path, (404, "WARN", "Unknown route"))
        event = {
            "request_id": uuid.uuid4().hex,
            "service": "lab08-api",
            "level": level,
            "status_code": status,
            "route": path if path in ROUTES else "unknown",
            "message": message,
            "duration_ms": round((perf_counter() - start) * 1000, 3),
        }
        request = Request(FLUENTD_URL, data=json.dumps(event).encode(),
                          headers={"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=2) as response:
                response.read()
        except OSError:
            self.respond(503, {"message": "Fluentd did not accept the event"})
            return
        self.respond(status, {"request_id": event["request_id"], "message": message})

    def log_message(self, fmt, *args):
        # Keep the stdlib HTTP logger from recording IP addresses or query strings.
        return


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8008), Handler).serve_forever()
