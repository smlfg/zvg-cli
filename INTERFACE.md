# Schnittstelle: zvg-cli

Vertrag für den Bau. Abweichungen sind nur zulässig, wenn `docs/UX.md` und
dieses Dokument gemeinsam geändert werden. Python-Paket: `zvg_cli`,
Console-Script: `zvg`, zusätzlich startbar als `python -m zvg_cli`.

## Aufruf

```text
zvg [--json] [--version] [--help] <unterkommando> [argumente]
```

`--json` ist global und wird zusätzlich von jedem Unterkommando akzeptiert.
`--version` gibt `zvg <version>` aus, `--help` zeigt die Hilfe. Beide enden mit
Exit 0.

## Unterkommandos

### `zvg suche [SUCHBEGRIFF ...]`

Sucht Termine. Der positionale Suchbegriff ist optional. Ist er eine fünfstellige
Zahl, wird er als PLZ verwendet, sonst als Ort. `--ort`/`--plz` haben Vorrang;
werden positionaler Begriff und `--ort`/`--plz` gleichzeitig gesetzt, ist das ein
Usage-Fehler (Exit 2).

| Option | Bedeutung |
|---|---|
| `--land KÜRZEL` | Bundesland (`bw`, `by`, `be`, `br`, `hb`, `hh`, `he`, `mv`, `ni`, `nw`, `rp`, `sl`, `sn`, `st`, `sh`, `th`). Default: Config `land`, sonst `bw`. |
| `--gericht NAME` | Amtsgericht per Name, tippfehlertolerant. Mehrdeutig: nummerierte Auswahl im TTY, ohne TTY Liste + Exit 2. |
| `--ort ORT` | Ort. |
| `--plz PLZ` | Postleitzahl. |
| `--str STRASSE` | Straße (optional). |
| `--hnr HAUSNUMMER` | Hausnummer (optional). |
| `--ortsteil ORTSTEIL` | Ortsteil (optional). |
| `--objekt ART` | Objektart, siehe Aliase unten. Mehrfach erlaubt. |
| `--min-wert EUR` | Mindest-Verkehrswert in Euro, clientseitig. |
| `--max-wert EUR` | Höchst-Verkehrswert in Euro, clientseitig. |
| `--von DATUM` | Termin ab Datum (inklusive), clientseitig. |
| `--bis DATUM` | Termin bis Datum (inklusive), clientseitig. Nicht mit `--in-tagen` kombinierbar. |
| `--in-tagen N` | Termin in den nächsten N Tagen ab heute (inklusive). Setzt `von=heute`, `bis=heute+N`; nicht mit `--bis` kombinierbar. |
| `--sortierung termin\|wert` | Sortierung nach Termin (Default, aufsteigend) oder Verkehrswert (aufsteigend). Clientseitig nach den Filtern. |
| `--limit N` | Höchstens N Treffer nach Filtern und Sortierung. `N >= 1`. |

Datumsformate: `JJJJ-MM-TT` oder `TT.MM.JJJJ`. Euro-Beträge dürfen `250000`,
`250.000`, `250.000,00`, `250000.00` oder `250000 EUR` enthalten. Ungültige
Werte sind Usage-Fehler (Exit 2).

Objekt-Aliase (Groß-/Kleinschreibung egal):

- `reihenhaus` → Reihenhaus
- `doppelhaus`, `doppelhaushaelfte` → Doppelhaushälfte
- `einfamilienhaus`, `haus` → Einfamilienhaus bzw. alle Hausarten
- `mehrfamilienhaus` → Mehrfamilienhaus
- `wohnung`, `eigentumswohnung` → Eigentumswohnung (alle Zimmergrößen)
- `wohn-und-geschaeftshaus`, `geschaeftshaus` → Wohn- und Geschäftshaus
- `garage` → Garage
- `grundstueck`, `baugrundstueck` → (Bau-)Grundstück
- `gewerbe` → gewerblich genutzte Objekte
- `sonstiges` → sonstige Objekte

Die Objektart wird an das Portal gesendet und zusätzlich clientseitig gegen die
Objektbezeichnung jedes Treffers geprüft.

### `zvg zeige KENNUNG [--erster]`

Zeigt ein Verfahren. `KENNUNG` ist eine der folgenden Formen:

- `<land>/<zvg_id>`, z. B. `bw/8679`,
- eine numerische `zvg_id`, z. B. `8679` (Bundesland aus `--land`, Config oder
  Default `bw`),
- ein Aktenzeichen, z. B. `0002 K 0026/2025`,
- ein Stichwort. Mehrere Treffer: im TTY nummerierte Auswahl; ohne TTY wird
  die Liste ausgegeben und Exit 2. `--erster` wählt ohne Nachfrage den ersten
  Treffer.

| Option | Bedeutung |
|---|---|
| `--land KÜRZEL` | Bundesland für numerische IDs und die Stichwortsuche. Default wie bei `suche`. |
| `--erster` | Bei mehrdeutigem Stichwort/Aktenzeichen den ersten Treffer nehmen, ohne Prompt. |

### `zvg gerichte [--land KÜRZEL]`

Listet die Amtsgerichte eines Bundeslandes als Namen (eine Zeile pro Gericht).
Default-Bundesland wie bei `suche`.

### `zvg kalender KENNUNG [--land KÜRZEL]`

Gibt den Termin als iCalendar-Datei (`.ics`) auf stdout aus. `KENNUNG` wie bei
`zeige`; `--land` wie dort. Der Kalendereintrag enthält mindestens
`BEGIN:VCALENDAR`, `VERSION:2.0`, `PRODID:-//zvg-cli//DE`, `BEGIN:VEVENT`,
`UID`, `DTSTAMP`, `DTSTART` in `Europe/Berlin`, `DTEND` (eine Stunde später),
`SUMMARY`, `LOCATION`, `DESCRIPTION`, `URL`, `END:VEVENT` und `END:VCALENDAR`
mit CRLF-Zeilenenden. Mit `--json` wird statt der Rohdatei ein JSON-Objekt mit
dem Feld `ics` ausgegeben.

### `zvg watch [FILTER WIE suche] [--reset]`

Beobachtet eine gespeicherte Suche. Akzeptiert alle Filter und Optionen von
`suche` (ohne `--erster`).

- Erster Aufruf für eine Filterkombination: speichert den Ausgangsstand und
  meldet `Ausgangsstand gespeichert: N Termine`.
- Folgende Aufrufe: zeigen nur Termine, deren `<land>/<zvg_id>` seit dem
  letzten Aufruf neu ist. Ohne neue Termine: `Keine neuen Termine seit dem
  letzten Aufruf.`
- `--reset` verwirft den gespeicherten Stand und legt beim selben Aufruf einen
  neuen Ausgangsstand an.
- Der Zustand wird erst geschrieben, wenn die Suche erfolgreich war. Bei
  Quellenfehlern bleibt der alte Stand erhalten.

Der Watch-Zustand liegt unter `$XDG_STATE_HOME/zvg-cli/` (Default
`~/.local/state/zvg-cli/`), Ordner `0700`, Dateien `0600`. Der Dateiname ist
ein SHA-256-Hash der normalisierten Filterkombination.

### `zvg config [SCHLÜSSEL] [WERT]`

- `zvg config` gibt alle gespeicherten Werte aus.
- `zvg config SCHLÜSSEL` gibt einen Wert aus.
- `zvg config SCHLÜSSEL WERT` speichert einen Wert.
- Erlaubte Schlüssel: `land`, `ort`, `plz`, `gericht`, `objekt`, `max-wert`,
  `min-wert`, `sortierung`.
- Unbekannter Schlüssel oder ungültiger Wert: Exit 2 mit nächstem Schritt.
- Config-Datei: `$XDG_CONFIG_HOME/zvg-cli/config.json` (Default
  `~/.config/zvg-cli/config.json`), Ordner `0700`, Datei `0600`. Sie enthält
  nur diese Einstellungen, keine Zugangsdaten.

## Filter- und Seitenreihenfolge

1. Suche beim Portal: Formular laden, Amtsgericht auflösen, `POST` mit
   `button=Suchen&all=1`.
2. Liefert die Antwort eine Blättersteuerung oder einen Link auf
   `seite=<n>`, werden die Folgeseiten über
   `index.php?button=Suchen&seite=<n>` mit denselben Formularfeldern
   nachgeladen, bis keine weitere Seite angezeigt wird, die Seite leer ist oder
   eine Sicherheitsgrenze von 50 Seiten erreicht ist.
3. Alle Treffer werden gesammelt und **clientseitig** gefiltert:
   Objektart, `--min-wert`, `--max-wert`, `--von`, `--bis`/`--in-tagen`,
   Stichwort. Filter greifen auf jeden Treffer, nicht nur auf die erste Seite.
4. Erst danach wird sortiert (`--sortierung`) und zuletzt `--limit`
   angewendet. Wenn nach dem Filtern weniger als N Treffer auf den bisher
   geladenen Seiten liegen, werden weitere Seiten geladen, bis N passende
   Treffer da sind oder die Quelle endet.
5. Die Ausgabe enthält nie einen Treffer, der einen Filter verletzt.

## Ausgabe

Ohne `--json`:

- stdout ist ein TTY: lesbarer Text.
- stdout ist kein TTY (Pipe, Agent): JSON (wie mit `--json`).

Mit `--json` steht auf stdout genau ein JSON-Objekt. Prompts und
Fehlermeldungen gehen an stderr, damit stdout parsebar bleibt.

### Text: Suche

```text
4 Termine in Baden-Wuerttemberg
1) Mi 09.12.2026 09:00 · Amtsgericht Mannheim · Eigentumswohnung (3 bis 4 Zimmer) · 288.000 €
   0002 K 0026/2025 · Musterweg 1, 00000 Mannheim
2) Mi 09.12.2026 11:00 · Amtsgericht Mannheim · Eigentumswohnung (3 bis 4 Zimmer) · 248.000 €
   0002 K 0021/2025 · Musterweg 2, 00000 Mannheim
```

Singular: `1 Termin in …`; leer: `0 Termine in …`. Die Kopfzeile nennt die
tatsächlich ausgegebenen Treffer. Verkehrswerte werden mit Tausenderpunkt und
ohne Nachkommastellen ausgegeben, Termine als `Wd TT.MM.JJJJ HH:MM`.

### Text: Detail

```text
Amtsgericht: Mannheim
Aktenzeichen: 0002 K 0026/2025
Termin: Mi 09.12.2026 09:00, noch 10 Tage
Verkehrswert: 288.000,00 €
Objekt: Eigentumswohnung (3 bis 4 Zimmer)
Lage: Musterweg 1, 00000 Mannheim
Grundbuch: Mannheim
Beschreibung: (3-Zi.-Wohnung mit Abstellraum und Wintergarten …)
Ort der Versteigerung: Amtsgericht Mannheim, Zweigstelle A 2,1 - Saal B001
Anhang: amtliche_Bekanntmachung1.pdf
```

Fehlende Felder werden weggelassen. Mehrere Verkehrswerte erscheinen als
`Verkehrswert: a) … / b) …`. Die Resttage beziehen sich auf `ZVG_HEUTE` bzw.
das heutige Datum; bei vergangenen Terminen entfällt die Restzeit oder lautet
`vergangen`.

### JSON-Objekte

Suche:

```json
{"unterkommando":"suche","land":"bw","anzahl":4,"treffer":[TREFFER,…]}
```

`TREFFER`:

```json
{"id":"bw/8679","land":"bw","zvg_id":"8679",
 "aktenzeichen":"0002 K 0026/2025","gericht":"Amtsgericht Mannheim",
 "objektart":"Eigentumswohnung (3 bis 4 Zimmer)",
 "adresse":"Musterweg 1, 00000 Mannheim",
 "verkehrswert":288000.0,"verkehrswerte":[288000.0],
 "termin":"2026-12-09T09:00:00","termin_text":"Mi 09.12.2026 09:00",
 "resttage":10,"url":"https://www.zvg-portal.de/index.php?button=showZvg&zvg_id=8679&land_abk=bw",
 "anhaenge":[{"name":"amtliche_Bekanntmachung1.pdf","url":"…"}]}
```

Detail (`zeige`):

```json
{"unterkommando":"zeige","verfahren":{…TREFFER…,
 "beschreibung":"…","grundbuch":"Mannheim",
 "ort_der_versteigerung":"Amtsgericht Mannheim, Zweigstelle A 2,1 - Saal B001"}}
```

`gerichte`: `{"unterkommando":"gerichte","land":"bw","gerichte":[{"name":"Mannheim","id":"B1601"}]}`

`watch`: `{"unterkommando":"watch","modus":"ausgangsstand|neu","anzahl":N,"treffer":[…]}`

`config`: `{"unterkommando":"config","werte":{"land":"bw",…}}`

`kalender` mit `--json`: `{"unterkommando":"kalender","ics":"BEGIN:VCALENDAR\r\n…"}`

Fehler mit `--json`: `{"fehler":"nicht gefunden","exit":1,"naechster_schritt":"…","details":"…"}`.

## Exit-Codes

| Code | Bedeutung |
|---|---|
| `0` | Erfolg, auch bei 0 Treffern oder unverändertem Watch-Stand. |
| `1` | Nicht gefunden oder fachlicher Fehler (unbekannte ID, mehrdeutig ohne Auswahl, leeres Detail). |
| `2` | Usage-Fehler (unbekanntes Unterkommando, ungültige Option, ungültiges Datum/Geld, mehrdeutiges Stichwort ohne TTY). |
| `3` | Netz-/Quellenfehler (Verbindung, Timeout, HTTP 5xx, unerwartetes HTML, Formular nicht parsebar). |
| `4` | Zugriff verweigert / Login erforderlich. Für dieses rein lesende Werkzeug reserviert; wird im Normalbetrieb nicht verwendet. |
| `130` | Abbruch durch Strg+C. |

Regeln für Fehler:

- Erst HTTP-Status und Inhaltstyp prüfen, dann parsen.
- Unbekannte Kennung in allen Formen: HTTP 404, HTTP 410, HTTP 3xx auf
  Such-/Startseite und HTTP 200 mit `error` oder falschem Inhalt (HTML statt
  Detail/JSON/ICS) → **Exit 1 „nicht gefunden“** mit nächstem Schritt.
- Kein Traceback bei Fehlern, Strg+C oder EOF. Fehler nennen den nächsten
  Schritt, z. B. ``Nächster Schritt: `zvg suche Mannheim --land bw` ``.
- Mit `--json` wird auch ein Fehler als genau ein JSON-Objekt ausgegeben.

## Umgebungsvariablen

| Variable | Bedeutung |
|---|---|
| `ZVG_BASE_URL` | Basis-URL des Portals, Default `https://www.zvg-portal.de`. Nur `http`/`https`, ohne Zugangsdaten; ungültig → Exit 2. Für Fake-Server in Tests. |
| `ZVG_HEUTE` | Bezugsdatum `JJJJ-MM-TT` für Resttage und `--in-tagen`. Nur für deterministische Tests; im Alltag gilt das heutige Datum. Ungültig → Exit 2. |
| `XDG_CONFIG_HOME` | Basis für die Config (`zvg-cli/config.json`). |
| `XDG_STATE_HOME` | Basis für den Watch-Zustand (`zvg-cli/`). |
| `XDG_CACHE_HOME` | Basis für den Cache (`zvg-cli/`). |
| `NO_COLOR` | Deaktiviert Farbausgabe, falls vorhanden. |

`ZVG_BASE_URL` und `ZVG_HEUTE` werden in `docs/UX.md` (`ux-meta`) dokumentiert
und in Tests gesetzt. Zugangsdaten gibt es nicht.

## Netzverhalten

- User-Agent: `zvg-cli/<version> (+https://github.com/smlfg/zvg-cli)`.
- Höchstens ein Request pro Sekunde (auch über Seitenwechsel).
- Cookies der Portal-Session nur im Speicher, nicht im Repo und nicht in
  Ausgaben.
- Cache für `GET`-Formular und `GET`-Detail: 10 Minuten unter
  `$XDG_CACHE_HOME/zvg-cli/` (Default `~/.cache/zvg-cli/`), Ordner `0700`,
  Dateien `0600`. Such-POSTs werden nicht gecacht.
- Anhänge werden nur als Link ausgegeben, nie automatisch geladen.
