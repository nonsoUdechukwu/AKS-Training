import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.partition("?")[0]
        status = HTTPStatus.OK
        if path == "/":
            message = os.environ.get("LAB_GREETING", "Welcome to AKS Training")
        elif path in {"/livez", "/readyz"}:
            message = "ok"
        else:
            status = HTTPStatus.NOT_FOUND
            message = "not found"

        payload = f"{message}\n".encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


if __name__ == "__main__":
    with ThreadingHTTPServer(("0.0.0.0", 8080), Handler) as server:
        server.serve_forever()
