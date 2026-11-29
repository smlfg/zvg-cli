"""Akzeptanztests: jede Sitzung aus docs/UX.md gegen den Fake-Server."""

from __future__ import annotations

from support import run_text, tool_env


def test_installation_und_erste_suche(ux_server, home):
    env = tool_env(home, ux_server.base_url)
    code, text = run_text(["suche", "Mannheim", "--land", "bw"], env)

    assert code == 0, text
    assert "4 Termine in Baden-Wuerttemberg" in text
    assert "Amtsgericht Mannheim" in text
    assert "Eigentumswohnung (3 bis 4 Zimmer)" in text
    assert "288.000 €" in text
    assert "0002 K 0026/2025" in text
    assert "Musterweg 1, 00000 Mannheim" in text
    assert "Traceback" not in text
    assert ux_server.requests, "kein Request am Fake-Server"


def test_suche_mit_objektart_und_hoechstwert(ux_server, home):
    env = tool_env(home, ux_server.base_url)
    code, text = run_text(
        ["suche", "--land", "bw", "--objekt", "wohnung", "--max-wert", "250000"],
        env,
    )

    assert code == 0, text
    assert "1 Termin in Baden-Wuerttemberg" in text
    assert "248.000 €" in text
    assert "0002 K 0021/2025" in text
    assert "288.000" not in text, "Verkehrswertfilter wurde nicht angewendet"
    assert "Traceback" not in text


def test_verfahren_im_detail_ansehen(ux_server, home):
    env = tool_env(home, ux_server.base_url)
    code, text = run_text(["zeige", "8679"], env)

    assert code == 0, text
    assert "Amtsgericht: Mannheim" in text
    assert "Aktenzeichen: 0002 K 0026/2025" in text
    assert "Termin: Mi 09.12.2026 09:00, noch 10 Tage" in text
    assert "Verkehrswert: 288.000,00 €" in text
    assert "Objekt: Eigentumswohnung (3 bis 4 Zimmer)" in text
    assert "Lage: Musterweg 1, 00000 Mannheim" in text
    assert "Ort der Versteigerung: Amtsgericht Mannheim, Zweigstelle A 2,1 - Saal B001" in text
    assert "Anhang: amtliche_Bekanntmachung1.pdf" in text
    assert "Traceback" not in text


def test_watch_ausgangsstand(ux_server, home):
    env = tool_env(home, ux_server.base_url)
    code, text = run_text(["watch", "--land", "bw", "--ort", "Mannheim"], env)

    assert code == 0, text
    assert "Ausgangsstand gespeichert: 4 Termine" in text
    assert "Beim nächsten Aufruf werden nur neue Termine angezeigt." in text
    assert "Traceback" not in text
    state_dir = home / ".local" / "state" / "zvg-cli"
    assert state_dir.is_dir(), "Watch-Zustand wurde nicht angelegt"
    assert list(state_dir.iterdir()), "Watch-Zustand ist leer"


def test_unbekannte_kennung(ux_server, home):
    env = tool_env(home, ux_server.base_url)
    code, text = run_text(["zeige", "999999999"], env)

    assert code == 1, text
    assert "nicht gefunden" in text.lower()
    assert "Nächster Schritt" in text
    assert "zvg suche" in text
    assert "Traceback" not in text
    assert any("zvg_id=999999999" in request.query for request in ux_server.requests)
