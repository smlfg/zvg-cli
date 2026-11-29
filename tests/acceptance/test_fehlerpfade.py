"""Akzeptanztests: „nicht gefunden“ in allen Formen des Dienstes.

Der echte Dienst liefert für unbekannte IDs HTTP 200 mit dem Body ``error``.
Zusätzlich muss das Tool die üblichen Fehlerformen 404, 410 und einen
302-Redirect auf die Such-/Startseite sauber als Exit 1 melden.
"""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from support import REPO, run_text, tool_env


class ErrorServer:
    """Kleiner lokaler Server mit den vier Fehlerformen für Detailabrufe."""

    def __init__(self, mode: str, repo: Path = REPO):
        self.mode = mode
        self.repo = repo
        self.requests: list[str] = []
        self._httpd: ThreadingHTTPServer | None = None
        self._thread: threading.Thread | None = None
        self.base_url = ""

    def __enter__(self) -> "ErrorServer":
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):  # noqa: D401 - leise
                return

            def do_GET(self):  # noqa: N802 - http.server-API
                outer._handle(self)

            def do_POST(self):  # noqa: N802 - http.server-API
                outer._handle(self)

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._httpd.daemon_threads = True
        self.base_url = f"http://127.0.0.1:{self._httpd.server_address[1]}"
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd.server_close()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def _fixture(self, relative: str) -> bytes:
        return (self.repo / relative).read_bytes()

    def _send(self, handler, status: int, ctype: str, body: bytes, location: str | None = None):
        handler.send_response(status)
        handler.send_header("Content-Type", ctype)
        if location is not None:
            handler.send_header("Location", location)
        handler.send_header("Content-Length", str(len(body)))
        handler.end_headers()
        if handler.command != "HEAD":
            handler.wfile.write(body)

    def _handle(self, handler: BaseHTTPRequestHandler) -> None:
        length = int(handler.headers.get("Content-Length", "0") or "0")
        if length:
            handler.rfile.read(length)
        parts = urlsplit(handler.path)
        query = parse_qs(parts.query, keep_blank_values=True)
        self.requests.append(handler.path)

        if "zvg_id" in query:
            if self.mode == "404":
                self._send(
                    handler,
                    404,
                    "text/html; charset=utf-8",
                    b"<html><body>nicht gefunden</body></html>",
                )
            elif self.mode == "410":
                self._send(
                    handler,
                    410,
                    "text/html; charset=utf-8",
                    b"<html><body>nicht gefunden</body></html>",
                )
            elif self.mode == "302":
                self._send(
                    handler,
                    302,
                    "text/html; charset=utf-8",
                    b"",
                    location="/index.php?button=Termine%20suchen",
                )
            elif self.mode == "html":
                self._send(handler, 200, "text/html; charset=utf-8", b"error")
            else:  # pragma: no cover - Absicherung
                self._send(handler, 500, "text/plain; charset=utf-8", b"unknown mode")
            return

        button = (query.get("button") or [""])[0]
        if button.startswith("Termine"):
            self._send(
                handler,
                200,
                "text/html; charset=utf-8",
                self._fixture("tests/fixtures/ux/formular.html"),
            )
            return
        if button == "Suchen":
            self._send(
                handler,
                200,
                "text/html; charset=utf-8",
                self._fixture("tests/fixtures/ux/suche_mannheim.html"),
            )
            return
        self._send(handler, 404, "text/html; charset=utf-8", b"not found")


@pytest.mark.parametrize("mode", ["404", "410", "302", "html"])
@pytest.mark.parametrize(
    "command",
    [("zeige", "999999999"), ("kalender", "999999999")],
    ids=["zeige", "kalender"],
)
def test_unbekannte_kennung_alle_formen(mode, command, home):
    with ErrorServer(mode) as server:
        env = tool_env(home, server.base_url)
        code, text = run_text(list(command), env)

    assert code == 1, f"{command} bei {mode}: Exit {code}\n{text}"
    lower = text.lower()
    assert "nicht gefunden" in lower, f"{command} bei {mode}: {text}"
    assert "nächster schritt" in lower, f"{command} bei {mode}: {text}"
    assert "traceback" not in lower, f"{command} bei {mode}: {text}"
    assert any("zvg_id=999999999" in path for path in server.requests), (
        f"{command} bei {mode}: kein Detailabruf am Fake-Server"
    )
