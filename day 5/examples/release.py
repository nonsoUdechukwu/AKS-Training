import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)
        status = 200
        if url.path == "/":
            sample = parse_qs(url.query).get("sample", [""])[0]
            profile = os.environ.get("PROFILE", "healthy")
            if profile == "flaky" and sample in {"4", "8", "12"}:
                status = 503
            elif profile == "slow":
                time.sleep(0.35)
        elif url.path not in {"/readyz", "/livez"}:
            status = 404
        body = b"ok\n" if status == 200 else b"unavailable\n"
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    with ThreadingHTTPServer(("0.0.0.0", 8080), Handler) as server:
        server.serve_forever()
