# Pflicht-QA: zvg-cli

- Datum: 2026-11-30
- Version/Commit: `zvg 0.1.0`, HEAD `b988a76` (`docs(ux): UX-Gate-Bericht`)
- Installation: `pipx install git+https://github.com/smlfg/zvg-cli`, Protokoll
  `scratch/qa/pipx-install.log`; alle Aufrufe über
  `PATH=$PWD/scratch/pipx/bin:$PATH`, nicht aus `scratch/venv`.
- Umgebung: `HOME`/`XDG_*` unter `scratch/qa/`, temporäre Dateien unter
  `scratch/tmp`. Live nur lesende Abfragen an `https://www.zvg-portal.de`
  (GET Formular/Detail, POST Suche = lesende Formularaktion). Kein Login, keine
  schreibende Aktion.
- Zusätzlich komplett gegen `tests/harness/fake_server.py` mit den
  `ux-routes` aus `docs/UX.md`.
- Testsuite: `scratch/venv/bin/pytest -q` → **81 passed**, Exit 0.

## Ergebnis

**40 von 45 Prüfungen OK, 5 FAIL.** Die FAILs haben zwei Ursachen:
Preisfilter bei mehreren Verkehrswerten und das globale `--json` vor dem
Unterkommando.

## Prüftabelle

| # | Prüfung | Befehl | Erwartet | Ergebnis | Beleg (gekürzt) |
|---|---|---|---|---|---|
| 1 | Frische pipx-Installation | `zvg --version` nach `pipx install git+…` | `zvg 0.1.0`, Binary im PATH | OK | `scratch/pipx/bin/zvg`, Log „installed package zvg-cli 0.1.0“ |
| 2 | Globale Hilfe | `zvg --help` | Exit 0, Unterkommandos sichtbar | OK | 6 Unterkommandos, Exit 0 |
| 3 | Hilfe je Unterkommando | `zvg suche --help` … `zvg config --help` | Exit 0 | OK | 6× Exit 0 |
| 4 | Schnellstart 1 (Fake) | `zvg suche Mannheim --land bw` | 4 Termine Mannheim | OK | `scratch/qa/fake-1.log`: 4 Termine |
| 5 | Schnellstart 2 (Fake) | `zvg suche --land bw --objekt wohnung --max-wert 250000` | 1 Termin 248.000 € | OK | `scratch/qa/fake-2.log` |
| 6 | Schnellstart 3 (Fake) | `zvg zeige 8679` | Detail Mannheim | OK | `scratch/qa/fake-3.log` |
| 7 | Schnellstart 4 (Fake) | `zvg watch --land bw --ort Mannheim` | Ausgangsstand 4 | OK | `scratch/qa/fake-4.log` |
| 8 | Schnellstart 5 (Fake) | `zvg zeige 999999999` | Exit 1, nächster Schritt | OK | `scratch/qa/fake-5.log` |
| 9 | Schnellstart 1 (live) | `zvg suche Mannheim --land bw` | 4 inhaltlich passende Termine | OK | `scratch/qa/live-1.log`: 4 Termine, Gericht Mannheim |
| 10 | Schnellstart 2 (live) | `zvg suche --land bw --objekt wohnung --max-wert 250000` | 7 Treffer, Wohnung, Preis ≤ 250.000 € | OK | `scratch/qa/live-2.log`: 7 Treffer, 100.000–248.000 € |
| 11 | Schnellstart 3 (live) | `zvg zeige 8679` | Detail mit Termin/Preis/Anhang | OK | `scratch/qa/live-3.log`: 288.000,00 €, 9 Tage, Anhang |
| 12 | Schnellstart 4 (live) | `zvg watch --land bw --ort Mannheim` | Ausgangsstand 4 | OK | `scratch/qa/live-4.log` |
| 13 | Schnellstart 5 (live) | `zvg zeige 999999999` | Exit 1, `nicht gefunden` | OK | `scratch/qa/live-5.log`: Exit 1 |
| 14 | Objektfilter über alle Treffer | `zvg --json suche --land bw --objekt wohnung` | Jeder Treffer Eigentumswohnung | OK | 9/9 Treffer mit „Eigentumswohnung“ |
| 15 | Preisfilter max über alle Treffer | `zvg --json suche --land bw --max-wert 250000` | Kein angezeigter Preis > 250.000 € | **FAIL** | 22 Treffer, darunter `bw/8674` 3.157.000 €, `bw/8654` 470.000 € |
| 16 | Preisfilter min über alle Treffer | `zvg --json suche --land bw --min-wert 300000` | Kein angezeigter Preis < 300.000 € | **FAIL** | 13 Treffer, darunter `bw/8640` 152.100 €, `bw/8688` 5.610 € |
| 17 | Preisfilter min+max | `zvg --json suche --land bw --min-wert 200000 --max-wert 250000` | Mindestens ein Wert im Bereich | **FAIL** | 13 Treffer, 7 ohne Wert in [200.000; 250.000], z. B. `bw/8640` [152.100; 546.500] |
| 18 | Datumsfilter von/bis | `zvg --json suche --land bw --von 2026-12-01 --bis 2026-12-31` | Alle Termine im Zeitraum | OK | 11/11 im Zeitraum |
| 19 | Datumsfilter in-tagen | `zvg --json suche --land bw --in-tagen 30` | Alle Termine heute … +30 | OK | 12/12 im Zeitraum |
| 20 | Sortierung Termin | `zvg --json suche --land bw` | Aufsteigend nach Termin | OK | 43 Treffer, Terminliste sortiert |
| 21 | Sortierung Wert | `zvg --json suche --land bw --sortierung wert` | Aufsteigend nach Verkehrswert | OK | 43 Treffer, Werte sortiert |
| 22 | Limit nach Filter | `zvg --json suche --land bw --max-wert 250000 --limit 3` | Genau 3 Treffer, Filter greift | OK | 3 Treffer, alle mit Wert ≤ 250.000 |
| 23 | Gericht mit Tippfehler | `zvg --json suche --land bw --gericht Manheim --limit 2` | Amtsgericht Mannheim | OK | 7 Treffer, alle Mannheim |
| 24 | Gericht mit Umlaut | `zvg --json suche --land by --gericht München` / `Muenchen` | Amtsgericht München | OK | beide Schreibweisen → München |
| 25 | Gericht mit Tippfehler 2 | `zvg --json suche --land bw --gericht Tettnagn --limit 1` | Amtsgericht Tettnang | OK | 1 Treffer Tettnang |
| 26 | Gerichte-Liste | `zvg --json gerichte --land bw` | Namen statt IDs | OK | 14 Gerichte, enthält Mannheim |
| 27 | PLZ positional | `zvg --json suche 88045 --land bw` | Treffer mit PLZ 88045 | OK | 1 Treffer, Adresse 88045 |
| 28 | Leeres Ergebnis | `zvg --json suche Atlantis --land bw` | 0 Treffer, Exit 0 | OK | `{"anzahl": 0}` |
| 29 | Netzfehler | `ZVG_BASE_URL=http://127.0.0.1:9 zvg --json suche Mannheim --land bw` | Exit 3, nächster Schritt, kein Traceback | OK | Exit 3, „Justizportal nicht erreichbar“ |
| 30 | Ungültige Basis-URL | `ZVG_BASE_URL=ftp://example.invalid zvg --json suche Mannheim --land bw` | Exit 2, JSON | OK | Exit 2, „Ungültige Basis-URL“ |
| 31 | Usage-Fehler | `--land xx`, `--max-wert abc`, `--von 2026-13-01` | Exit 2, nächster Schritt | OK | je Exit 2, JSON mit `naechster_schritt` |
| 32 | Detail per ID/Aktenzeichen | `zvg --json zeige bw/8679`, `zvg --json zeige '0002 K 0026/2025' --land bw` | Gleiches Verfahren | OK | beide `bw/8679` |
| 33 | Stichwort mehrdeutig ohne TTY | `zvg --json zeige Mannheim --land bw` | Exit 2, nummerierte Liste | OK | Exit 2, 7 Einträge in `details` |
| 34 | Stichwort `--erster` | `zvg --json zeige Mannheim --land bw --erster` | Erster Treffer ohne Prompt | OK | `bw/8661` |
| 35 | Auswahl im TTY | `zvg zeige Mannheim --land bw`, Eingabe `2` | Detail des 2. Treffers | OK | `scratch/qa/select2.log` |
| 36 | EOF/Strg+C | Auswahl mit `/dev/null` bzw. `^C` | Exit ≠ 0, kein Traceback | OK | EOF Exit 2, Strg+C Exit 130 |
| 37 | Kalender ICS | `zvg kalender 8679` | CRLF, Pflichtfelder | OK | `scratch/qa/termin.ics`: alle Felder, nur CRLF |
| 38 | Kalender `--json` nach Unterkommando | `zvg kalender 8679 --json` | JSON mit `ics` | OK | JSON-Objekt, `BEGIN:VCALENDAR` |
| 39 | Globales `--json` (Kalender) | `zvg --json kalender 8679` | JSON mit `ics` | **FAIL** | Gibt rohe ICS-Datei aus, kein JSON |
| 40 | Globales `--json` im TTY | `zvg --json suche Mannheim --land bw` | JSON | **FAIL** | Gibt Text aus; `zvg suche … --json` liefert JSON |
| 41 | JSON-Validität | `--json` bei `suche`, `zeige`, `gerichte`, `watch`, `config` | Genau ein parsebares JSON-Objekt | OK | alle mit `json.loads` geprüft |
| 42 | Watch zweiter Aufruf/Reset | `zvg watch --land bw --ort Mannheim` erneut, dann `--reset` | Keine neuen Termine, Reset legt Ausgangsstand an | OK | „Keine neuen Termine …“, Reset 4 Termine |
| 43 | Watch-Zustand Rechte | `find ~/.local/state/zvg-cli -printf '%m'` | Ordner 0700, Datei 0600 | OK | 700/600 |
| 44 | Config set/get + Rechte | `zvg config land by`, `zvg config land`, `zvg config` | Wert gespeichert, Datei 0600 | OK | `by`, Config 700/600 |
| 45 | Text vs. JSON (Pipe/TTY) | `zvg suche …` im PTY und in Pipe | TTY Text, Pipe JSON | OK | PTY Text, Pipe JSON |

## Offene FAILs

1. **Preisfilter bei mehreren Verkehrswerten (`--min-wert`/`--max-wert`).**
   Ein Verfahren mit mehreren Verkehrswerten (z. B. `bw/8674`:
   3.157.000 € und 89.110 €) wird aufgenommen, sobald *irgendein* Wert passt.
   Angezeigt wird aber nur der erste Wert. Dadurch erscheinen unter
   `--max-wert 250000` Treffer mit 3.157.000 € und unter `--min-wert 300000`
   Treffer mit 152.100 €. Bei gleichzeitigem min+max können Treffer ohne
   *einen* Wert im Bereich erscheinen.
   - Reproduktion: `zvg suche --land bw --max-wert 250000` →
     „22 Termine“, darunter `4) … 3.157.000 €`.
   - Reproduktion: `zvg suche --land bw --min-wert 300000` →
     „13 Termine“, darunter `1) … 152.100 €`.
   - Reproduktion: `zvg suche --land bw --min-wert 200000 --max-wert 250000`
     → 13 Treffer, 7 ohne Wert in [200.000; 250.000].
   - Beleg: `scratch/qa/live-max-text.log`, `scratch/qa/live-min-text.log`,
     `scratch/qa/minmax.json`, `scratch/qa/validate_live.log`.
   - Vermutete Stelle (nicht geändert): `src/zvg_cli/commands.py:72` und
     `src/zvg_cli/commands.py:74` prüfen min/max getrennt mit `any(...)` über
     `verkehrswerte`; `src/zvg_cli/commands.py:350` zeigt nur
     `verkehrswert` (erster Wert).

2. **Globales `--json` vor dem Unterkommando wird ignoriert.**
   `INTERFACE.md` sagt: „`--json` ist global und wird zusätzlich von jedem
   Unterkommando akzeptiert.“ `zvg --json kalender 8679` liefert jedoch die rohe
   ICS-Datei, und `zvg --json suche …` liefert im TTY Text. Nachgestellt
   funktioniert es (`zvg kalender 8679 --json`, `zvg suche … --json`).
   - Reproduktion: `zvg --json kalender 8679` → `BEGIN:VCALENDAR …`.
   - Reproduktion: `script -qc "zvg --json suche Mannheim --land bw" …` → Text.
   - Beleg: `scratch/qa/tty-global-json.log`, `scratch/qa/tty-sub-json.log`.
   - Vermutete Stelle (nicht geändert): `--json` wird in `src/zvg_cli/cli.py`
     am Hauptparser (`:73`) und an jedem Unterparser (`:89`, `:115`, `:124`,
     `:134`, `:160`) mit demselben Ziel registriert; der Default des
     Unterparsers überschreibt den global gesetzten Wert.

## Nicht geprüft / Hinweise

- Keine Login-/Schreibpfade vorhanden; UX09 entfällt zulässig.
- Die Live-Antworten des Portals enthalten teils `00000` als PLZ; das ist
  Quellverhalten und kein Fehler des Werkzeugs.
- Anhänge werden nur als Link ausgegeben; es wurde kein Anhang geladen.
