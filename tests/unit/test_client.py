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
