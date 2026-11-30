"""Unit-Tests: globales --json vor dem Unterkommando bleibt erhalten."""

from __future__ import annotations

from zvg_cli.cli import build_parser


def test_globales_json_vor_unterkommando_bleibt_gesetzt():
    parser = build_parser()
    for argv in (
        ["--json", "kalender", "8679"],
        ["--json", "suche", "Mannheim", "--land", "bw"],
        ["--json", "gerichte"],
    ):
        assert getattr(parser.parse_args(argv), "json", False) is True, argv


def test_json_nach_unterkommando_gesetzt():
    parser = build_parser()
    assert parser.parse_args(["kalender", "8679", "--json"]).json is True
    assert parser.parse_args(["suche", "--json"]).json is True


def test_json_default_ist_falsch():
    parser = build_parser()
    assert getattr(parser.parse_args(["suche"]), "json", False) is False
