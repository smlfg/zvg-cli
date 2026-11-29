# Anforderungen: zvg-cli

## Zweck

`zvg` bringt die öffentlichen Zwangsversteigerungstermine der Amtsgerichte aus
dem Justizportal [zvg-portal.de](https://www.zvg-portal.de/) ins Terminal.
Wohnungs- und Haussuchende, Kleinanleger, Makler und Agenten können Termine
nach Bundesland, Amtsgericht, Ort/PLZ und Objektart suchen, nach Verkehrswert
und Termin filtern, ein Verfahren im Detail ansehen, neue Termine einer
gespeicherten Suche beobachten und einen Termin als Kalenderdatei ausgeben.
Das Werkzeug ist rein lesend: kein Login, keine Gebote, keine schreibenden
Aktionen.

## Nutzer-Aufgaben

1. **Suchen:** „Welche Termine gibt es in Mannheim?“ – Suche nach Ort, PLZ,
   Amtsgericht (per Name, tippfehlertolerant) und Objektart.
2. **Eingrenzen:** „Welche Eigentumswohnungen unter 250.000 € werden in den
   nächsten zwei Monaten in Baden-Württemberg versteigert?“ – Filter nach
   Verkehrswert und Termin-Zeitraum, Sortierung und Limit.
3. **Prüfen:** „Was steht in dem Verfahren 0002 K 0026/2025?“ – Detailansicht
   mit Gericht, Aktenzeichen, Termin, Verkehrswert, Objekt/Lage, Beschreibung,
   Grundbuch, Ort der Versteigerung und Links zu Anhängen.
4. **Beobachten:** „Was ist seit meinem letzten Aufruf neu?“ – `watch` merkt
   sich den Ausgangsstand einer Suche und zeigt danach nur neue Termine.
5. **Mitnehmen:** Einen Termin als `.ics` exportieren oder die Treffer als
   JSON an einen Agenten weitergeben.

Die Kennung eines Verfahrens ist für Menschen `<land>/<zvg_id>` oder das
Aktenzeichen. Interne Portalnummern werden nie verlangt; die Suche per Ort,
Stichwort oder Aktenzeichen muss immer möglich sein.

## Nachfrage

Stand: **29.11.2026** (Demand-Gate aus dem Tool-Brief).

- GitHub-Suche nach `zvg-portal`, `zwangsversteigerung`, `zvg mcp` und
  `zvg cli`: **kein CLI- oder MCP-Werkzeug für Endnutzer**.
- PyPI: `zvg`, `zvg-portal` und `zvgportal` liefern **404**.
- Wiederkehrender Bedarf ist durch Eigenbauten belegt:
  - `larsborn/ZvgPortalScraper` (★5, Push 04.11.2026, Docker + MariaDB),
  - `ronnyhartenstein/zwangsversteigerung-zvg-portal-mailer` (★4,
    E-Mail-Benachrichtigung),
  - `black-snake/ZvgPortal-fetch` (★1, PowerShell-Modul),
  - `luccalb/zvg-portal` (★1, Python-Wrapper 2024, nicht auf PyPI),
  - `DerIngo/zvg-scraper` (02/2026, n8n-Workflow),
  - `bravomike87/zwangsversteigerungen` (Crawler 11/2026),
  - `thiagorb/zwangsversteigerung-scrapper` (07/2026),
  - kommerzielle Plattform Portal-Zvg (07/2026).
- Lücke: Es gibt kein installierbares Such- und Watch-Werkzeug für das
  Terminal.

## Datenquelle

Öffentliches Justizportal `https://www.zvg-portal.de/`, ausschließlich die
`index.php`-Endpunkte:

- Suchformular: `GET index.php?button=Termine%20suchen` (Session-Cookie,
  Bundesland- und Amtsgerichtslisten).
- Suche: `POST index.php?button=Suchen&all=1` mit Cookie und Referer.
  Fachlich lesend, auch wenn das Portal ein Formular-POST verlangt.
- Detail: `GET index.php?button=showZvg&zvg_id=<ID>&land_abk=<land>` mit
  Cookie und Referer.
- Anhänge (`button=showAnhang`) werden nur als Link ausgegeben, nicht
  heruntergeladen.
- `robots.txt` sperrt `/gerichte/` und `/templates/…`; diese Pfade werden
  nicht genutzt.

Die Live-Erkundung vom 29.11.2026 ist in `scratch/live/NOTIZEN.md`
dokumentiert. Antworten sind UTF-8-HTML. Das Portal liefert bei unbekannten
oder abgelaufenen IDs HTTP 200 mit dem Body `error` (5 Bytes), kein 404.

## Grenzen

- **Inoffiziell:** Das Werkzeug ist kein Angebot des Justizportals. HTML-
  Änderungen können die Auswertung brechen; dann meldet das Werkzeug einen
  Quellenfehler statt falscher Treffer.
- **Nur lesend:** Keine Anmeldung, keine Gebote, keine Speicherung beim
  Anbieter. Das Absenden des Suchformulars ist eine lesende Abfrage.
- **Live nur lesend getestet:** Alle Live-Aufrufe waren GET- oder
  Such-POST-Abfragen ohne Login; es wurden keine schreibenden Aktionen
  ausgelöst.
- **Keine Rechtsberatung:** Verkehrswerte, Termine und Beschreibungen werden
  unverändert aus der Quelle übernommen. Verbindlich ist allein die amtliche
  Bekanntmachung.
- **Höflichkeit:** höchstens ein Request pro Sekunde, User-Agent mit
  Repo-URL, Cache für Formular- und Detailseiten (10 Minuten). Keine
  Massendownloads von Anhängen.
- **Filter:** Verkehrswert, Termin-Zeitraum, Objektart und Stichwort filtert
  das Werkzeug clientseitig, weil das Portal sie nicht zuverlässig anbietet.
  Filter greifen vor Sortierung und `--limit`; bei Bedarf werden Folgeseiten
  nachgeladen.
- **Datenschutz:** Keine Konten, keine Zugangsdaten, keine echten
  Personendaten in Fixtures oder Logs. Testdaten nutzen `example.invalid`
  bzw. anonymisierte Adressen.

## Nicht-Ziele

- Kein Bieten, kein Login, keine Benachrichtigung per E-Mail oder Push.
- Keine eigene Datenbank und keine dauerhafte Speicherung von Verfahren
  außer dem lokalen Watch-Ausgangsstand.
- Keine Garantie auf Vollständigkeit oder Aktualität der Portal-Daten.
