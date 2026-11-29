# zvg-cli

Zwangsversteigerungstermine der Amtsgerichte aus dem amtlichen Justizportal
[zvg-portal.de](https://www.zvg-portal.de/) im Terminal durchsuchen. Nach
Bundesland, Amtsgericht (per Name), Ort/PLZ und Objektart suchen, nach
Verkehrswert und Termin filtern, Details eines Verfahrens ansehen, neue Termine
beobachten und einen Termin als `.ics` exportieren. Kein Login, keine Gebote,
nur lesende Abfragen.

## Schnellstart

```bash
pipx install git+https://github.com/smlfg/zvg-cli
zvg suche Mannheim --land bw
zvg suche --land bw --objekt wohnung --max-wert 250000
zvg zeige 8679
zvg watch --land bw --ort Mannheim
zvg zeige 999999999
```

Die ersten fünf Aufrufe zeigen Suche, gefilterte Suche, Detailansicht und den
Ausgangsstand einer Beobachtung. Der letzte Aufruf zeigt bewusst den
Fehlerpfad für eine unbekannte Kennung (Exit 1, `nicht gefunden`, nächster
Schritt).

Die Suche nimmt Ort, Amtsgericht und Objektart als Namen. `--land` ist das
Kürzel des Bundeslandes (`bw`, `by`, `nw`, …). Ohne `--land` gilt das in
`zvg config land` gespeicherte Bundesland, sonst `bw`.

## Befehle

- `zvg suche [ORT|PLZ] [--land bw] [--gericht NAME] [--objekt wohnung|haus|grundstueck|garage|gewerbe] [--min-wert EUR] [--max-wert EUR] [--von DATUM] [--bis DATUM | --in-tagen N] [--sortierung termin|wert] [--limit N]`
- `zvg zeige KENNUNG|AKTENZEICHEN|STICHWORT [--erster]` – Detailansicht, bei Mehrdeutigkeit nummerierte Auswahl im Terminal
- `zvg gerichte [--land bw]` – Amtsgerichte eines Bundeslandes
- `zvg kalender KENNUNG` – Termin als `.ics` auf stdout
- `zvg watch [Filter wie suche] [--reset]` – neue Termine seit dem letzten Aufruf
- `zvg config land bw` / `zvg config ort Mannheim` – Standardwerte speichern
- `zvg --version`, `zvg --help`

Im Terminal ist die Ausgabe lesbar (Verkehrswert in Euro, Termin mit Resttagen).
Für Agenten und Pipes gibt es `--json`; ohne TTY ist die Ausgabe automatisch
JSON. Fehler nennen den nächsten Schritt. Details stehen in
[INTERFACE.md](INTERFACE.md).

## Filter

Objektart, Verkehrswert und Termin-Zeitraum filtert das Werkzeug clientseitig,
weil das Portal sie nicht zuverlässig anbietet. Filter greifen vor Sortierung
und `--limit`; bei Bedarf werden Folgeseiten nachgeladen, bis genug passende
Treffer da sind. Ein Treffer, der einen Filter verletzt, wird nie ausgegeben.

## Installation und Konfiguration

`pipx install git+https://github.com/smlfg/zvg-cli` legt den Befehl `zvg` in den
PATH. Konfiguration liegt unter `~/.config/zvg-cli` (0600), Watch-Zustand unter
`~/.local/state/zvg-cli` (0700), Cache unter `~/.cache/zvg-cli` (0700).
`ZVG_BASE_URL` überschreibt die Basis-URL des Portals, `ZVG_HEUTE` setzt das
Bezugsdatum für Tests.

## Exit-Codes

| Code | Bedeutung |
|---|---|
| `0` | Erfolg, auch bei 0 Treffern |
| `1` | Nicht gefunden oder fachlicher Fehler |
| `2` | Usage-Fehler (Option, Datum, mehrdeutige Auswahl ohne TTY) |
| `3` | Netz- oder Quellenfehler |
| `4` | Zugriff verweigert / Login erforderlich (reserviert) |
| `130` | Abbruch mit Strg+C |

## Inoffiziell

Dieses Werkzeug ist ein inoffizieller Zugang zum öffentlichen Justizportal. Es
ist kein Angebot des Portals und keine Rechtsberatung. Verbindlich ist allein
die amtliche Bekanntmachung. Änderungen am HTML des Portals können die
Auswertung brechen; dann meldet `zvg` einen Quellenfehler statt falscher
Treffer.

## Datenschutz und Fairness

Das Werkzeug liest nur öffentliche Terminseiten, lädt Anhänge nicht
massenhaft und hält mindestens eine Sekunde zwischen zwei Anfragen ein.
Anhänge wie Exposés oder Gutachten werden als Link ausgegeben.

## Lizenz

MIT, Copyright smlfg.
