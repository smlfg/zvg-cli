"""Unit-Tests: Client validiert Basis-URL und meldet Netzfehler sauber."""

from __future__ import annotations

import socket

import pytest

from zvg_cli.client import Client
from zvg_cli.errors import SourceError, UsageError


def test_ungueltige_basis_url():
    with pytest.raises(UsageError):
        Client("ftp://example.invalid")
    with pytest.raises(UsageError):
        Client("https://user:pass@example.invalid")


def test_netzfehler_wird_source_error():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with Client(f"http://127.0.0.1:{port}") as client:
        with pytest.raises(SourceError):
            client.get_form(use_cache=False)


class _Antwort:
    status_code = 200
    headers = {"content-type": "text/html; charset=utf-8"}

    def __init__(self, text: str) -> None:
        self.text = text


def test_kaputter_cache_zeitstempel_wird_ignoriert(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    client = Client("https://example.invalid")
    path = client._cache_path("test")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"ts": "kaputt", "text": "zwischengespeichert"}', encoding="utf-8")
    assert client._cache_read("test") is None


def test_suche_meldet_unerwartete_kurze_antwort():
    client = Client("https://example.invalid")
    client._session_ready = True
    client._request = lambda *args, **kwargs: _Antwort("error")
    with pytest.raises(SourceError):
        client.search_page([])
