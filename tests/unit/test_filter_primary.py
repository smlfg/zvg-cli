"""Unit-Tests: clientseitiger Preisfilter prüft den angezeigten Verkehrswert."""

from __future__ import annotations

import datetime as dt

from zvg_cli.commands import _make_filter


def _item(*werte: float) -> dict:
    return {
        "verkehrswerte": list(werte),
        "verkehrswert": werte[0] if werte else None,
        "objektart": "Eigentumswohnung",
        "termin": "2026-12-09T09:00:00",
    }


def _filter(min_wert=None, max_wert=None):
    return _make_filter(
        min_wert=min_wert,
        max_wert=max_wert,
        von=None,
        bis=None,
        objekt_aliases=[],
    )


def test_max_wert_prueft_angezeigten_wert():
    assert _filter(max_wert=250000)(_item(248000.0))
    assert not _filter(max_wert=250000)(_item(3157000.0, 89110.0))
    assert not _filter(max_wert=250000)(_item(470000.0, 20000.0))


def test_min_wert_prueft_angezeigten_wert():
    assert _filter(min_wert=300000)(_item(3157000.0, 89110.0))
    assert not _filter(min_wert=300000)(_item(152100.0, 546500.0))
    assert not _filter(min_wert=300000)(_item(5610.0, 8970.0, 606000.0))


def test_min_und_max_gemeinsam_auf_angezeigtem_wert():
    matches = _filter(min_wert=200000, max_wert=250000)
    assert matches(_item(248000.0))
    assert not matches(_item(152100.0, 231000.0))
    assert not matches(_item(3157000.0, 231000.0))


def test_preisfilter_ohne_wert():
    assert not _filter(max_wert=250000)(_item())
    assert _filter()(_item())


def test_zeitraum_filter_bleibt_erhalten():
    matches = _make_filter(
        min_wert=None,
        max_wert=None,
        von=dt.date(2026, 12, 1),
        bis=dt.date(2026, 12, 31),
        objekt_aliases=[],
    )
    assert matches(_item(100000.0))
    assert not matches({**_item(100000.0), "termin": "2027-01-02T09:00:00"})
