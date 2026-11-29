"""Gemeinsame Helfer für die Akzeptanztests (nur Standardbibliothek)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

REPO = Path(__file__).resolve().parents[2]
HARNESS = REPO / "tests" / "harness"
ACCEPTANCE = Path(__file__).resolve().parent


def _ensure_paths() -> None:
    for path in (str(ACCEPTANCE), str(HARNESS), str(REPO), str(REPO / "src")):
        if path not in sys.path:
            sys.path.insert(0, path)


_ensure_paths()


def tool_env(home: Path, base_url: str | None = None) -> dict[str, str]:
    """Umgebung für einen Tool-Subprozess, komplett innerhalb des Repos."""
    env = dict(os.environ)
    pythonpath = [str(REPO / "src"), str(REPO), str(HARNESS)]
    env.update(
        {
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(home / ".config"),
            "XDG_DATA_HOME": str(home / ".local" / "share"),
            "XDG_STATE_HOME": str(home / ".local" / "state"),
            "XDG_CACHE_HOME": str(home / ".cache"),
            "PYTHONPATH": os.pathsep.join(pythonpath),
            "PYTHONUNBUFFERED": "1",
            "TERM": "xterm",
            "LANG": "C.UTF-8",
            "ACCEPTANCE_SANDBOX": "1",
            "ACCEPTANCE_NET_LOG": str(home / "net.log"),
            "ZVG_HEUTE": "2026-11-29",
        }
    )
    if base_url is not None:
        env["ZVG_BASE_URL"] = base_url
    return env


def tool_argv(*args: str) -> list[str]:
    return [sys.executable, "-m", "zvg_cli", *args]


def run_text(
    args: Sequence[str],
    env: dict[str, str],
    *,
    timeout: float = 60.0,
) -> tuple[int | None, str]:
    """Startet das Tool in einem PTY und liefert (Exit-Code, Text ohne ANSI)."""
    from ux_session import PtySession, strip_ansi

    session = PtySession(tool_argv(*args), env=env, cwd=REPO)
    code = session.wait_exit(timeout)
    text = strip_ansi(session.transcript)
    session.close()
    return code, text


def run_json(
    args: Sequence[str],
    env: dict[str, str],
    *,
    timeout: float = 60.0,
) -> dict[str, Any]:
    """Startet das Tool mit --json und liefert das geparste JSON-Objekt."""
    proc = subprocess.run(
        tool_argv("--json", *args),
        cwd=str(REPO),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=timeout,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"`zvg --json {' '.join(args)}` endete mit Exit {proc.returncode}\n"
            f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        )
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(
            f"`zvg --json {' '.join(args)}` lieferte kein JSON: {exc}\n"
            f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        ) from exc


def results(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Trefferliste aus einem Such-/Watch-JSON-Objekt."""
    for key in ("treffer", "ergebnisse", "results"):
        value = payload.get(key)
        if isinstance(value, list):
            return value
    raise AssertionError(f"JSON-Objekt ohne Trefferliste: {payload!r}")


def value_of(treffer: dict[str, Any]) -> float:
    """Erster Verkehrswert eines Treffers als Zahl."""
    value = treffer.get("verkehrswert")
    if isinstance(value, (int, float)):
        return float(value)
    values = treffer.get("verkehrswerte")
    if isinstance(values, list) and values:
        return float(values[0])
    raise AssertionError(f"Treffer ohne Verkehrswert: {treffer!r}")
