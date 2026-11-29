from __future__ import annotations

import shutil
import sys
import tempfile
from pathlib import Path

import pytest

ACCEPTANCE = Path(__file__).resolve().parent
if str(ACCEPTANCE) not in sys.path:
    sys.path.insert(0, str(ACCEPTANCE))

from support import REPO  # noqa: E402


@pytest.fixture
def home() -> Path:
    """Frisches HOME unterhalb von scratch/tmp, nie außerhalb des Repos."""
    base = REPO / "scratch" / "tmp"
    base.mkdir(parents=True, exist_ok=True)
    path = Path(tempfile.mkdtemp(prefix="zvg-test-home-", dir=base))
    for relative in (".config", ".local/share", ".local/state", ".cache"):
        (path / relative).mkdir(parents=True, exist_ok=True)
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


@pytest.fixture(scope="session")
def ux_spec():
    from ux_spec import parse

    return parse(REPO / "docs" / "UX.md")


@pytest.fixture
def ux_server(ux_spec):
    from fake_server import FakeServer

    with FakeServer(ux_spec, REPO) as server:
        yield server
