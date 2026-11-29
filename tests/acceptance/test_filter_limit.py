"""Akzeptanztests: clientseitige Filter vor Sortierung und --limit.

Die Fixtures liefern sechs Treffer auf zwei Seiten. Auf Seite 1 liegen jeweils
weniger passende Treffer als das Limit verlangt; die fehlenden Treffer stehen
auf Seite 2. Das Tool muss Folgeseiten nachladen, filtern, sortieren und erst
danach das Limit anwenden.
"""

from __future__ import annotations

import datetime as dt

import pytest

from support import REPO, results, run_json, tool_env, value_of
from fake_server import FakeServer
from ux_spec import Route, UxSpec


def _paged_spec() -> UxSpec:
    html = "text/html; charset=utf-8"
    return UxSpec(
        meta={"tool": "zvg", "base_url_env": "ZVG_BASE_URL"},
        routes=[
            Route(
                method="GET",
                path="/index.php",
                query_contains="button=Termine",
                response="tests/fixtures/ux/formular.html",
                status=200,
                content_type=html,
            ),
            Route(
                method="POST",
                path="/index.php",
                query_contains="seite=3",
                response="tests/fixtures/ux/suche_seite3.html",
                status=200,
                content_type=html,
            ),
            Route(
                method="POST",
                path="/index.php",
                query_contains="seite=2",
                response="tests/fixtures/ux/suche_seite2.html",
                status=200,
                content_type=html,
            ),
            Route(
                method="POST",
                path="/index.php",
                query_contains="button=Suchen",
                response="tests/fixtures/ux/suche_seite1.html",
                status=200,
                content_type=html,
            ),
        ],
    )


@pytest.fixture
def paged_server():
    with FakeServer(_paged_spec(), REPO) as server:
        yield server


def _suche(server, home, *args: str) -> tuple[list[dict], FakeServer]:
    env = tool_env(home, server.base_url)
    payload = run_json(["suche", "--land", "bw", *args], env)
    return results(payload), server


def _assert_seite2_geladen(server: FakeServer) -> None:
    queries = [request.query for request in server.requests]
    assert any("seite=2" in query for query in queries), (
        "Folgeseite 2 wurde nicht geladen: " + repr(queries)
    )


def test_limit_nach_max_wert_laedt_folgeseite(paged_server, home):
    treffer, server = _suche(
        paged_server, home, "--max-wert", "200000", "--limit", "2"
    )

    assert len(treffer) == 2
    assert all(value_of(item) <= 200000 for item in treffer), treffer
    _assert_seite2_geladen(server)


def test_limit_nach_min_wert_laedt_folgeseite(paged_server, home):
    treffer, server = _suche(
        paged_server, home, "--min-wert", "330000", "--limit", "2"
    )

    assert len(treffer) == 2
    assert all(value_of(item) >= 330000 for item in treffer), treffer
    _assert_seite2_geladen(server)


def test_limit_nach_objektart_laedt_folgeseite(paged_server, home):
    treffer, server = _suche(
        paged_server, home, "--objekt", "wohnung", "--limit", "2"
    )

    assert len(treffer) == 2
    assert all("wohnung" in str(item["objektart"]).lower() for item in treffer), treffer
    _assert_seite2_geladen(server)


def test_limit_nach_zeitraum_laedt_folgeseite(paged_server, home):
    treffer, server = _suche(
        paged_server,
        home,
        "--von",
        "2026-12-15",
        "--bis",
        "2026-12-31",
        "--limit",
        "2",
    )

    assert len(treffer) == 2
    for item in treffer:
        tag = dt.date.fromisoformat(str(item["termin"])[:10])
        assert dt.date(2026, 12, 15) <= tag <= dt.date(2026, 12, 31), item
    _assert_seite2_geladen(server)


def test_limit_nach_in_tagen_laedt_folgeseite(paged_server, home):
    treffer, server = _suche(paged_server, home, "--in-tagen", "30", "--limit", "4")

    assert len(treffer) == 4
    for item in treffer:
        tag = dt.date.fromisoformat(str(item["termin"])[:10])
        assert dt.date(2026, 11, 29) <= tag <= dt.date(2026, 12, 29), item
    _assert_seite2_geladen(server)


def test_filter_vor_sortierung_und_limit(paged_server, home):
    treffer, server = _suche(
        paged_server,
        home,
        "--max-wert",
        "200000",
        "--sortierung",
        "wert",
        "--limit",
        "2",
    )

    assert len(treffer) == 2
    assert [value_of(item) for item in treffer] == [120000.0, 180000.0], treffer
    assert all(value_of(item) <= 200000 for item in treffer), treffer
    _assert_seite2_geladen(server)
