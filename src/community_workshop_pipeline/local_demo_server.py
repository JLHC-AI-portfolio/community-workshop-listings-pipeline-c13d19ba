from __future__ import annotations

from collections import defaultdict
from contextlib import AbstractContextManager
from functools import partial
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlparse

from .config import SITES_DIR


class DemoFixtureRequestHandler(BaseHTTPRequestHandler):
    fixtures_root: Path = SITES_DIR
    request_counts: defaultdict[str, int] = defaultdict(int)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        request_path = parsed.path or "/"
        if request_path == "/":
            request_path = "/index.html"

        self.__class__.request_counts[request_path] += 1

        if request_path == "/paginated/page-2.html" and self.__class__.request_counts[request_path] == 1:
            self.send_response(503)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Retry-After", "0")
            self.end_headers()
            self.wfile.write(b"Transient upstream hiccup. Retry this page once.")
            return

        if request_path == "/session/open-house":
            self.send_response(302)
            self.send_header("Set-Cookie", "member_preview=granted; Path=/session")
            self.send_header("Location", "/session/schedule.html")
            self.end_headers()
            return

        if request_path == "/session/schedule.html":
            cookie_header = self.headers.get("Cookie", "")
            if "member_preview=granted" not in cookie_header:
                self.send_response(403)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.end_headers()
                self.wfile.write(b"Preview cookie required before viewing this schedule.")
                return

        self._serve_fixture(request_path)

    def _serve_fixture(self, request_path: str) -> None:
        relative_path = request_path.lstrip("/")
        target = self.__class__.fixtures_root / relative_path
        if not target.exists() or not target.is_file():
            self.send_response(404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Fixture not found.")
            return

        content_type = "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.end_headers()
        self.wfile.write(target.read_bytes())

    def log_message(self, format: str, *args) -> None:  # noqa: A003
        return


class DemoFixtureServer(AbstractContextManager["DemoFixtureServer"]):
    def __init__(self, host: str = "127.0.0.1", port: int = 0):
        self.host = host
        self.port = port
        self._server: ThreadingHTTPServer | None = None
        self._thread: Thread | None = None

    @property
    def base_url(self) -> str:
        if self._server is None:
            raise RuntimeError("Server has not been started.")
        return f"http://{self.host}:{self._server.server_address[1]}"

    def __enter__(self) -> "DemoFixtureServer":
        handler = partial(DemoFixtureRequestHandler)
        DemoFixtureRequestHandler.request_counts = defaultdict(int)
        self._server = ThreadingHTTPServer((self.host, self.port), handler)
        self._thread = Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, exc_tb) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
        if self._thread is not None:
            self._thread.join(timeout=2)

    def serve_forever(self) -> None:
        with self:
            assert self._server is not None
            self._server.serve_forever()

