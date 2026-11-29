"""Unit-Tests: Fehlervertrag und Version/Help ohne Netz."""

from __future__ import annotations

import json

import pytest

from zvg_cli.cli import main


def _json_object(captured: str) -> dict:
    lines = [line for line in captured.splitlines() if line.strip()]
    assert len(lines) == 1, captured
    return json.loads(lines[0])


def test_version_exit_null(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "zvg 0.1.0" in capsys.readouterr().out


def test_help_exit_null(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    assert "UNTERKOMMANDO" in capsys.readouterr().out


@pytest.mark.parametrize(
    "args",
    [
        ["--json", "quatsch"],
        ["--json", "suche", "--limit", "0"],
        ["--json", "suche", "--von", "09/12/2026"],
    ],
)
def test_usage_fehler_als_genau_ein_json(args, capsys):
    code = main(args)
    out = capsys.readouterr().out
    payload = _json_object(out)
    assert code == 2
    assert payload["exit"] == 2
    assert payload["fehler"]
    assert payload["naechster_schritt"]


def test_ungueltige_base_url(monkeypatch, capsys):
    monkeypatch.setenv("ZVG_BASE_URL", "ftp://example.invalid")
    code = main(["--json", "suche"])
    payload = _json_object(capsys.readouterr().out)
    assert code == 2
    assert payload["exit"] == 2


def test_strg_c_ohne_traceback(monkeypatch, capsys):
    def boom(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr("zvg_cli.commands.Client.collect", boom)
    code = main(["suche"])
    captured = capsys.readouterr()
    assert code == 130
    assert "Abgebrochen" in captured.err
    assert "Traceback" not in captured.err


def test_eof_ohne_traceback(monkeypatch, capsys):
    def boom(*args, **kwargs):
        raise EOFError

    monkeypatch.setattr("zvg_cli.commands.Client.collect", boom)
    code = main(["suche"])
    captured = capsys.readouterr()
    assert code == 2
    assert "Traceback" not in captured.err
