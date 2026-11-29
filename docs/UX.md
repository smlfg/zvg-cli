# UX-Spec: zvg

`zvg` macht die Zwangsversteigerungstermine der Amtsgerichte aus dem amtlichen
Justizportal im Terminal durchsuchbar. Menschen geben Ort, Amtsgericht und
Objektart als Namen an, nicht als interne Nummern. Das Werkzeug ist rein lesend:
Es gibt keinen Login, keine Gebote und keine schreibenden Aktionen.

## Meta

```ux-meta
{"tool": "zvg",
 "install": "pipx install git+https://github.com/smlfg/zvg-cli",
 "base_url_env": "ZVG_BASE_URL",
 "env": {"ZVG_HEUTE": "2026-11-29"}}
```

`ZVG_HEUTE` ist nur für deterministische Tests gesetzt. Im Alltag nimmt das
Werkzeug das heutige Datum. `ZVG_BASE_URL` überschreibt die Basis-URL des
Justizportals, damit die Sitzungen gegen den Fake-Server laufen können.

## Sitzungen

### Installation und erste Suche

Nach der Installation steht `zvg` im PATH. Der Suchbegriff ist positional; das
Bundesland wird als Kürzel übergeben. Die Ausgabe zeigt Termin, Gericht,
Objektart, Verkehrswert und Aktenzeichen, damit ein Mensch ohne Nachschlagen
weiterarbeiten kann.

```ux-session
$ pipx install git+https://github.com/smlfg/zvg-cli
$ zvg suche Mannheim --land bw
< 4 Termine in Baden-Wuerttemberg
< 1) Mi 09.12.2026 09:00 · Amtsgericht Mannheim · Eigentumswohnung (3 bis 4 Zimmer) · 288.000 €
< 0002 K 0026/2025 · Musterweg 1, 00000 Mannheim
< 2) Mi 09.12.2026 11:00 · Amtsgericht Mannheim · Eigentumswohnung (3 bis 4 Zimmer) · 248.000 €
< 0002 K 0021/2025 · Musterweg 2, 00000 Mannheim
! exit 0
```

### Suche mit Objektart und Höchstwert

Objektart und Verkehrswert filtern die Treffer. Der Verkehrswertfilter greift
im Werkzeug, weil das Portal ihn nicht selbst anbietet. Er wird vor einem
möglichen `--limit` angewendet.

```ux-session
$ zvg suche --land bw --objekt wohnung --max-wert 250000
< 1 Termin in Baden-Wuerttemberg
< 1) Mi 09.12.2026 11:00 · Amtsgericht Mannheim · Eigentumswohnung (3 bis 4 Zimmer) · 248.000 €
< 0002 K 0021/2025 · Musterweg 2, 00000 Mannheim
! exit 0
```

### Ein Verfahren im Detail ansehen

`zeige` nimmt die Kennung aus der Suche oder ein Aktenzeichen. Die Detailansicht
nennt Gericht, Aktenzeichen, Termin mit Resttagen, Verkehrswert, Objekt und Lage,
den Ort der Versteigerung und Anhänge wie die amtliche Bekanntmachung.

```ux-session
$ zvg zeige 8679
< Amtsgericht: Mannheim
< Aktenzeichen: 0002 K 0026/2025
< Termin: Mi 09.12.2026 09:00, noch 10 Tage
< Verkehrswert: 288.000,00 €
< Objekt: Eigentumswohnung (3 bis 4 Zimmer)
< Lage: Musterweg 1, 00000 Mannheim
< Ort der Versteigerung: Amtsgericht Mannheim, Zweigstelle A 2,1 - Saal B001
< Anhang: amtliche_Bekanntmachung1.pdf
! exit 0
```

### Neue Termine für eine gespeicherte Suche beobachten

`watch` speichert beim ersten Aufruf den Ausgangsstand. Jeder weitere Aufruf
zeigt nur Termine, die seitdem dazugekommen sind. Der Zustand liegt unter
`~/.local/state/zvg-cli` (Ordner 0700, Datei 0600).

```ux-session
$ zvg watch --land bw --ort Mannheim
< Ausgangsstand gespeichert: 4 Termine
< Beim nächsten Aufruf werden nur neue Termine angezeigt.
! exit 0
```

### Unbekannte Kennung

Das Portal antwortet auf eine unbekannte Kennung mit HTTP 200 und dem Text
`error`. `zvg` macht daraus einen klaren Fehler mit nächstem Schritt und Exit 1,
keinen Traceback.

```ux-session
$ zvg zeige 999999999
< nicht gefunden
< Nächster Schritt: `zvg suche Mannheim --land bw`
! exit 1
```

## Lesende Routen

Alle Sitzungen sind lesend. Das Absenden des Suchformulars ist eine lesende
Aktion; es wird kein Gebot abgegeben und nichts gespeichert. Der Fake-Server
liefert die gekürzten und anonymisierten Live-Antworten aus
`tests/fixtures/ux/`.

```ux-routes
[{"method":"GET","path":"/index.php","query_contains":"button=Termine","response":"tests/fixtures/ux/formular.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"POST","path":"/index.php","query_contains":"button=Suchen","response":"tests/fixtures/ux/suche_mannheim.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"GET","path":"/index.php","query_contains":"zvg_id=999999999","response":"tests/fixtures/ux/nicht_gefunden.html","status":200,"content_type":"text/html; charset=utf-8"},
 {"method":"GET","path":"/index.php","query_contains":"zvg_id=8679","response":"tests/fixtures/ux/detail_8679.html","status":200,"content_type":"text/html; charset=utf-8"}]
```

Es gibt keine schreibende Aktion und deshalb keine `ux-formsteps`. UX09 entfällt,
weil das Werkzeug weder Login noch Credentials kennt.
