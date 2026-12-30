"""Local page: python -m dinner.server, then open http://localhost:8782"""
import json
import sys
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

from . import agent
from .foods import DIETS
from .shelf import FILE, Shelf

PAGE = Path(__file__).parent.parent / "site" / "index.html"
busy = Lock()


class Handler(BaseHTTPRequestHandler):
    def send(self, body, kind="application/json", code=200):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            return self.send(PAGE.read_bytes(), "text/html")
        if self.path == "/options":
            return self.send(dict(day=self.server.day, stores=list(self.server.shelves), diets=list(DIETS)))
        self.send(dict(error="not found"), code=404)

    def do_POST(self):
        try:
            q = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 10000)))
            with busy:
                r = agent.plan(self.server.shelves[q["store"]], int(q["people"]), float(q["budget"]), q["diet"], str(q.get("wish", "")))
            self.send(r)
        except (KeyError, ValueError, TypeError) as e:
            self.send(dict(error=str(e) if isinstance(e, ValueError) else "The request could not be read."), code=400)
        except (urllib.error.URLError, OSError):
            self.send(dict(error="The language model does not answer. Start Ollama and try again."), code=503)

    def log_message(self, *a):
        pass


def main(port=8782):
    if not FILE.exists():
        sys.exit("Run python -m dinner.shelf first.")
    d = json.loads(FILE.read_text(encoding="utf8"))
    s = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    s.day, s.shelves = d["day"], {k: Shelf(v) for k, v in d["stores"].items()}
    print(f"http://localhost:{port}", flush=True)
    s.serve_forever()


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 8782)
