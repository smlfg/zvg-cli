"""Unit-Tests: HTML-Auswertung gegen die anonymisierten Fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from zvg_cli.errors import NotFoundError
from zvg_cli.html_parse import (
    next_page,
    parse_detail,
    parse_form,
    parse_results,
    result_total,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "ux"


def read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_formular_enthaelt_gerichte_und_objektarten():
    info = parse_form(read("formular.html"))

    assert ("Mannheim", "B1601") in info.gerichte["bw"]
    assert info.gerichte["by"][0][0] == "München"
    assert info.objektarten["6"] == "Eigentumswohnung (3 bis 4 Zimmer)"
    assert info.land_namen["bw"] == "Baden-Wuerttemberg"


def test_suche_parst_alle_vier_treffer():
    treffer = parse_results(read("suche_mannheim.html"), "bw", "https://example.invalid")

    assert len(treffer) == 4
    first = treffer[0]
    assert first["id"] == "bw/8679"
    assert first["aktenzeichen"] == "0002 K 0026/2025"
    assert first["gericht"] == "Amtsgericht Mannheim"
    assert first["objektart"] == "Eigentumswohnung (3 bis 4 Zimmer)"
    assert first["adresse"] == "Musterweg 1, 00000 Mannheim"
    assert first["verkehrswert"] == 288000.0
    assert first["termin_text"] == "Mi 09.12.2026 09:00"
    assert first["anhaenge"][0]["name"] == "Amtliche Bekanntmachung"
    assert first["url"].startswith("https://example.invalid/index.php?button=showZvg")


def test_suche_parst_mehrere_verkehrswerte():
    treffer = parse_results(read("suche_mannheim.html"), "bw", "https://example.invalid")

    assert treffer[3]["verkehrswerte"] == [17500000.0, 480000.0]
    assert treffer[3]["verkehrswert"] == 17500000.0


def test_insgesamt_und_naechste_seite():
    seite1 = read("suche_seite1.html")
    seite2 = read("suche_seite2.html")

    assert result_total(seite1) == 6
    assert next_page(seite1, 1) == 2
    assert next_page(seite2, 2) is None


def test_detail_parst_alle_felder():
    detail = parse_detail(
        read("detail_8679.html"), "bw", "8679", "https://example.invalid"
    )

    assert detail["aktenzeichen"] == "0002 K 0026/2025"
    assert detail["gericht"] == "Amtsgericht Mannheim"
    assert detail["objektart"] == "Eigentumswohnung (3 bis 4 Zimmer)"
    assert detail["adresse"] == "Musterweg 1, 00000 Mannheim"
    assert detail["verkehrswert"] == 288000.0
    assert detail["termin"] == "2026-12-09T09:00:00"
    assert detail["grundbuch"] == "Mannheim"
    assert detail["ort_der_versteigerung"].endswith("Saal B001")
    assert detail["anhaenge"][0]["name"] == "amtliche_Bekanntmachung1.pdf"


def test_detail_error_ist_nicht_gefunden():
    with pytest.raises(NotFoundError):
        parse_detail("error", "bw", "999999999", "https://example.invalid")
