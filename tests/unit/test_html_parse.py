"""Unit-Tests: HTML-Auswertung gegen die anonymisierten Fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from zvg_cli.errors import NotFoundError
from zvg_cli.html_parse import (
    _money_values,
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


def test_live_format_ohne_anfuehrungszeichen():
    form = (
        "<select id=obj_liste name=obj_liste>"
        "<option value=3>Einfamilienhaus</option>"
        "<option value='9'>Garage</option>"
        "</select>"
    )
    info = parse_form(form)
    assert info.objektarten == {"3": "Einfamilienhaus", "9": "Garage"}

    suche = (
        "<H2>Alle Termine, Insgesamt 1</h2>"
        "<TR><TD><nobr>Aktenzeichen&nbsp;&nbsp;</nobr></td><td><strong>"
        "<a aria-label='Zwangsversteigerung Detailansicht' target=blank_ "
        "href=index.php?button=showZvg&zvg_id=42&land_abk=bw>"
        "<nobr>0002 K 0026/2025&nbsp;(Detailansicht)</nobr></a></strong></td></tr>"
        "<TR><TD>Amtsgericht</td><td><strong>Mannheim in Baden-Wuerttemberg"
        "</strong></td></tr>"
        "<TR><TD>Objekt/Lage</td><td><strong>Eigentumswohnung (3 bis 4 Zimmer)"
        "<!--Lage--->:</strong> H 7 9, 00000 Mannheim, Innenstadt</td></tr>"
        "<TR><TD><nobr>Verkehrswert in &#128;&nbsp;</nobr></td><td><strong>"
        "<p>820.000,00 Euro</p></strong></td></tr>"
        "<TR><TD>Termin</td><td>Montag, 30. November 2026, 14:00 Uhr</td></tr>"
        "<tr><td></td><td><a aria-label='Amtliche Bekanntmachung' target=_blank "
        "href=\"?button=showAnhang&land_abk=bw&file_id=1&zvg_id=42 \"/>"
        "Amtliche Bekanntmachung</a></td></tr>"
    )
    treffer = parse_results(suche, "bw", "https://example.invalid")
    assert len(treffer) == 1
    assert treffer[0]["id"] == "bw/42"
    assert treffer[0]["verkehrswert"] == 820000.0
    assert treffer[0]["adresse"] == "H 7 9, 00000 Mannheim"
    assert treffer[0]["anhaenge"][0]["name"] == "Amtliche Bekanntmachung"

    detail = (
        "<ul>Amtsgericht: Mannheim in Baden-Wuerttemberg</ul>"
        "<table border=0 id=anzeige>"
        "<tr><td><strong>0002&nbsp;K&nbsp;0026/&nbsp;2025</strong></td>"
        "<td>(letzte Aktualisierung)</td></tr>"
        "<tr><td>Verkehrswert in &#128;:</td><td><p>288.000,00 Euro</p></td></tr>"
        "<tr><td>Termin:</td><td>Mittwoch, 09. Dezember 2026, 09:00 Uhr</td></tr>"
        "</table>"
    )
    parsed = parse_detail(detail, "bw", "42", "https://example.invalid")
    assert parsed["aktenzeichen"] == "0002 K 0026/2025"
    assert parsed["verkehrswert"] == 288000.0


def test_zubehoer_zaehlt_nicht_als_verkehrswert():
    html = (
        "<p>152.100,- &euro; zu laufender Nummer 1</p>"
        "<p>davon entf&auml;llt auf Zubeh&ouml;r: 100,- &euro; "
        "(Einbauk&uuml;che)</p>"
        "<p>546.500,- &euro; zu laufender Nummer 2</p>"
        "<p>500,- &euro; (Einbauk&uuml;che Erdgeschoss)</p>"
    )
    assert _money_values(html) == [152100.0, 546500.0]


def test_detail_termin_trotz_verschachtelter_tabelle():
    detail = (
        "<table><tr><td>Verkehrswert:</td><td><strong>"
        "<p>152.100,- &euro; zu laufender Nummer 1</p>"
        "<p>davon entf&auml;llt auf Zubeh&ouml;r: 100,- &euro;</p>"
        "<table><tr><td>Bank:</td><td>Musterbank</td></tr></table>"
        "</strong></td></tr>"
        "<tr><td>Termin:</td><td><strong>Montag, 30. November 2026, "
        "14:00 Uhr</strong></td></tr></table>"
    )
    parsed = parse_detail(detail, "bw", "8640", "https://example.invalid")
    assert parsed["verkehrswerte"] == [152100.0]
    assert parsed["termin"] == "2026-11-30T14:00:00"
