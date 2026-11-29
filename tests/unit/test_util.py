"""Unit-Tests: Datum, Geld und Formatierung."""

from __future__ import annotations

import datetime as dt

import pytest

from zvg_cli.errors import UsageError
from zvg_cli.util import (
    format_euro,
    format_termin,
    parse_date_input,
    parse_german_datetime,
    parse_money,
    resttage,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("250000", 250000.0),
        ("250.000", 250000.0),
        ("250.000,00", 250000.0),
        ("250000.00", 250000.0),
        ("250000 EUR", 250000.0),
        ("17.500.000,00", 17500000.0),
        ("152.100,-", 152100.0),
        ("100,- €", 100.0),
    ],
)
def test_geldformate(raw, expected):
    assert parse_money(raw) == expected


@pytest.mark.parametrize("raw", ["", "abc", "NaN", "inf"])
def test_ungueltiges_geld(raw):
    with pytest.raises(UsageError):
        parse_money(raw)


def test_datum_formate():
    assert parse_date_input("2026-12-09") == dt.date(2026, 12, 9)
    assert parse_date_input("09.12.2026") == dt.date(2026, 12, 9)
    with pytest.raises(UsageError):
        parse_date_input("09/12/2026")


def test_deutsches_datum_mit_wochentag():
    termin = parse_german_datetime("Mittwoch, 09. Dezember 2026, 09:00 Uhr")

    assert termin == dt.datetime(2026, 12, 9, 9, 0)
    assert format_termin(termin) == "Mi 09.12.2026 09:00"
    assert resttage(termin, dt.date(2026, 11, 29)) == 10


def test_euro_formatierung():
    assert format_euro(288000) == "288.000 €"
    assert format_euro(288000, 2) == "288.000,00 €"
