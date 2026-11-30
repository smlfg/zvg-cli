"""Kommandozeile für zvg."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any

from . import __version__
from .commands import (
    cmd_config,
    cmd_gerichte,
    cmd_kalender,
    cmd_suche,
    cmd_watch,
    cmd_zeige,
)
from .errors import ZvgError, UsageError


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        raise UsageError(
            message,
            hint="Nächster Schritt: `zvg --help` lesen.",
        )


def _add_json(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--json",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Ausgabe als JSON (auch bei Pipe automatisch).",
    )


def _add_suche_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "suchbegriff",
        nargs="*",
        help="Ort oder fünfstellige PLZ (optional).",
    )
    parser.add_argument("--land", help="Bundesland-Kürzel, z. B. bw.")
    parser.add_argument("--gericht", help="Amtsgericht per Name.")
    parser.add_argument("--ort", help="Ort.")
    parser.add_argument("--plz", help="Postleitzahl.")
    parser.add_argument("--str", dest="strasse", help="Straße.")
    parser.add_argument("--hnr", help="Hausnummer.")
    parser.add_argument("--ortsteil", help="Ortsteil.")
    parser.add_argument(
        "--objekt",
        action="append",
        help="Objektart, z. B. wohnung, haus, grundstueck, garage.",
    )
    parser.add_argument("--min-wert", dest="min_wert", help="Mindest-Verkehrswert.")
    parser.add_argument("--max-wert", dest="max_wert", help="Höchst-Verkehrswert.")
    parser.add_argument("--von", help="Termin ab Datum (JJJJ-MM-TT oder TT.MM.JJJJ).")
    parser.add_argument("--bis", help="Termin bis Datum.")
    parser.add_argument(
        "--in-tagen",
        dest="in_tagen",
        type=int,
        help="Termin in den nächsten N Tagen.",
    )
    parser.add_argument(
        "--sortierung",
        choices=["termin", "wert"],
        help="Sortierung nach Termin (Default) oder Verkehrswert.",
    )
    parser.add_argument("--limit", type=int, help="Höchstens N Treffer.")
    _add_json(parser)


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="zvg",
        description=(
            "Zwangsversteigerungstermine der Amtsgerichte aus dem "
            "Justizportal durchsuchen."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    _add_json(parser)
    sub = parser.add_subparsers(dest="command", metavar="UNTERKOMMANDO")

    suche = sub.add_parser(
        "suche",
        help="Termine suchen.",
        description="Sucht Termine nach Ort, PLZ, Amtsgericht und Objektart.",
    )
    _add_suche_arguments(suche)
    suche.set_defaults(func=cmd_suche)

    zeige = sub.add_parser(
        "zeige",
        help="Ein Verfahren im Detail anzeigen.",
        description=(
            "Zeigt ein Verfahren per <land>/<zvg_id>, zvg_id, Aktenzeichen "
            "oder Stichwort."
        ),
    )
    zeige.add_argument("kennung", help="Kennung, Aktenzeichen oder Stichwort.")
    zeige.add_argument("--land", help="Bundesland-Kürzel, z. B. bw.")
    zeige.add_argument(
        "--erster",
        action="store_true",
        help="Bei mehreren Treffern ohne Nachfrage den ersten nehmen.",
    )
    _add_json(zeige)
    zeige.set_defaults(func=cmd_zeige)

    gerichte = sub.add_parser(
        "gerichte",
        help="Amtsgerichte eines Bundeslandes auflisten.",
        description="Listet die Amtsgerichte eines Bundeslandes als Namen.",
    )
    gerichte.add_argument("--land", help="Bundesland-Kürzel, z. B. bw.")
    _add_json(gerichte)
    gerichte.set_defaults(func=cmd_gerichte)

    kalender = sub.add_parser(
        "kalender",
        help="Termin als iCalendar-Datei ausgeben.",
        description="Gibt den Termin eines Verfahrens als .ics auf stdout aus.",
    )
    kalender.add_argument("kennung", help="Kennung, Aktenzeichen oder Stichwort.")
    kalender.add_argument("--land", help="Bundesland-Kürzel, z. B. bw.")
    _add_json(kalender)
    kalender.set_defaults(func=cmd_kalender)

    watch = sub.add_parser(
        "watch",
        help="Neue Termine einer gespeicherten Suche beobachten.",
        description=(
            "Merkt sich den Ausgangsstand einer Suche und zeigt danach nur "
            "neue Termine."
        ),
    )
    _add_suche_arguments(watch)
    watch.add_argument(
        "--reset",
        action="store_true",
        help="Gespeicherten Stand verwerfen und neu anlegen.",
    )
    watch.set_defaults(func=cmd_watch)

    config = sub.add_parser(
        "config",
        help="Standardwerte speichern und anzeigen.",
        description="Zeigt oder speichert Standardwerte für Suchen.",
    )
    config.add_argument("schluessel", nargs="?", help="Schlüssel, z. B. land.")
    config.add_argument("wert", nargs="?", help="Wert, z. B. bw.")
    _add_json(config)
    config.set_defaults(func=cmd_config)

    return parser


def _report_error(exc: ZvgError, as_json: bool) -> int:
    if as_json:
        payload = {
            "fehler": exc.message,
            "exit": exc.exit_code,
            "naechster_schritt": exc.hint or "",
            "details": exc.details,
        }
        print(json.dumps(payload, ensure_ascii=False))
    else:
        print(exc.message, file=sys.stderr)
        if isinstance(exc.details, list):
            for entry in exc.details:
                print(f"  - {entry}", file=sys.stderr)
        elif exc.details:
            print(str(exc.details), file=sys.stderr)
        if exc.hint:
            print(exc.hint, file=sys.stderr)
    return exc.exit_code


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    json_requested = "--json" in arguments
    args: Any = None
    try:
        parser = build_parser()
        args = parser.parse_args(arguments)
        json_requested = bool(json_requested or getattr(args, "json", False))
        if not getattr(args, "command", None):
            parser.print_help()
            return 0
        return int(args.func(args))
    except ZvgError as exc:
        return _report_error(exc, json_requested)
    except KeyboardInterrupt:
        print("Abgebrochen.", file=sys.stderr)
        return 130
    except EOFError:
        return _report_error(
            UsageError(
                "Eingabe abgebrochen",
                hint="Nächster Schritt: Befehl erneut ausführen.",
            ),
            json_requested,
        )
    except BrokenPipeError:
        return 1
    except Exception as exc:  # noqa: BLE001 - nie Traceback im Terminal
        if os.environ.get("ZVG_DEBUG"):
            raise
        return _report_error(
            ZvgError(
                "Unerwarteter Fehler",
                hint="Nächster Schritt: Befehl erneut ausführen oder Issue melden.",
                details=f"{type(exc).__name__}: {exc}",
            ),
            json_requested,
        )
