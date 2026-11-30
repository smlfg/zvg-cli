"""Unterkommandos für zvg."""

from __future__ import annotations

import datetime as dt
import json
import re
import sys
from typing import Any, Callable

from .client import Client
from .config import load_config
from .errors import NotFoundError, UsageError
from .filters import matches_object, object_ids, resolve_objects
from .html_parse import parse_detail, parse_form
from .util import (
    LAND_NAMES,
    ascii_fold,
    format_euro,
    format_termin,
    land_name,
    parse_date_input,
    parse_money,
    resttage,
    today_from_env,
)


def use_json(args: Any) -> bool:
    return bool(getattr(args, "json", False) or not sys.stdout.isatty())


def emit_json(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False))


def _finalize(treffer: list[dict[str, Any]], today: dt.date) -> list[dict[str, Any]]:
    for item in treffer:
        termin = None
        if item.get("termin"):
            try:
                termin = dt.datetime.fromisoformat(str(item["termin"]))
            except ValueError:
                termin = None
        item["resttage"] = resttage(termin, today)
    return treffer


def _termin_key(item: dict[str, Any]):
    return (item.get("termin") is None, item.get("termin") or "")


def _wert_key(item: dict[str, Any]):
    value = item.get("verkehrswert")
    return (value is None, float(value) if value is not None else 0.0)


def _sort(treffer: list[dict[str, Any]], sortierung: str) -> None:
    treffer.sort(key=_wert_key if sortierung == "wert" else _termin_key)


def _make_filter(
    *,
    min_wert: float | None,
    max_wert: float | None,
    von: dt.date | None,
    bis: dt.date | None,
    objekt_aliases: list[str],
) -> Callable[[dict[str, Any]], bool]:
    def matches(item: dict[str, Any]) -> bool:
        values = item.get("verkehrswerte") or []
        wert = values[0] if values else item.get("verkehrswert")
        if min_wert is not None or max_wert is not None:
            if wert is None:
                return False
            if min_wert is not None and wert < min_wert:
                return False
            if max_wert is not None and wert > max_wert:
                return False
        if not matches_object(item.get("objektart", ""), objekt_aliases):
            return False
        if von is not None or bis is not None:
            termin = item.get("termin")
            if not termin:
                return False
            try:
                tag = dt.date.fromisoformat(str(termin)[:10])
            except ValueError:
                return False
            if von is not None and tag < von:
                return False
            if bis is not None and tag > bis:
                return False
        return True

    return matches


def _resolve_land(args: Any, config: dict[str, str]) -> str:
    land = (getattr(args, "land", None) or config.get("land") or "bw").strip().lower()
    if land not in LAND_NAMES:
        raise UsageError(
            f"Unbekanntes Bundesland: {land!r}",
            hint=f"Nächster Schritt: Kürzel wählen: {', '.join(sorted(LAND_NAMES))}",
        )
    return land


def _choose(options: list[Any], labels: list[str], *, was: str) -> Any:
    if len(options) == 1:
        return options[0]
    if sys.stdin.isatty() and sys.stdout.isatty():
        for index, label in enumerate(labels, 1):
            print(f"{index}) {label}", file=sys.stderr)
        try:
            answer = input(f"Auswahl [1-{len(options)}]: ")
        except EOFError as exc:
            raise UsageError(
                "Keine Auswahl getroffen",
                hint="Nächster Schritt: Nummer eingeben oder Namen genauer angeben.",
            ) from exc
        text = answer.strip()
        if not text:
            raise UsageError(
                "Keine Auswahl getroffen",
                hint="Nächster Schritt: Nummer eingeben oder Namen genauer angeben.",
            )
        try:
            index = int(text)
        except ValueError as exc:
            raise UsageError(
                f"Ungültige Auswahl: {text!r}",
                hint=f"Nächster Schritt: Zahl zwischen 1 und {len(options)} eingeben.",
            ) from exc
        if not 1 <= index <= len(options):
            raise UsageError(
                f"Ungültige Auswahl: {index}",
                hint=f"Nächster Schritt: Zahl zwischen 1 und {len(options)} eingeben.",
            )
        return options[index - 1]
    raise UsageError(
        f"Mehrdeutige Auswahl für {was!r}",
        hint="Nächster Schritt: Namen genauer angeben oder im Terminal auswählen.",
        details=labels,
    )


def _resolve_gericht(client: Client, land: str, name: str) -> tuple[str, str]:
    info = parse_form(client.get_form(use_cache=True))
    candidates = info.gerichte.get(land, [])
    if not candidates:
        raise UsageError(
            f"Keine Amtsgerichte für {land_name(land)} gefunden",
            hint="Nächster Schritt: anderes Bundesland mit --land wählen.",
        )
    needle = ascii_fold(name).strip()
    exact = [entry for entry in candidates if ascii_fold(entry[0]) == needle]
    if exact:
        return exact[0]
    from difflib import SequenceMatcher

    scored = []
    for entry in candidates:
        score = SequenceMatcher(None, needle, ascii_fold(entry[0])).ratio()
        if score >= 0.6:
            scored.append((score, entry))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    if not scored:
        raise UsageError(
            f"Kein Amtsgericht passt zu {name!r}",
            hint=f"Nächster Schritt: `zvg gerichte --land {land}` ansehen.",
        )
    if len(scored) > 1 and scored[0][0] - scored[1][0] < 0.05:
        options = [entry for _, entry in scored]
        selected = _choose(
            options, [entry[0] for entry in options], was=name
        )
        return selected
    return scored[0][1]


def build_search_fields(
    *,
    land: str,
    ger_id: str,
    ger_name: str,
    ort: str,
    plz: str,
    strasse: str,
    hnr: str,
    ortsteil: str,
    objekte: list[str],
) -> list[tuple[str, str]]:
    fields: list[tuple[str, str]] = [
        ("ger_name", ger_name),
        ("order_by", "2"),
        ("land_abk", land),
        ("ger_id", ger_id),
    ]
    for name in ("az1", "az2", "az3", "az4", "art"):
        fields.append((name, ""))
    for oid in objekte:
        fields.append(("obj_arr[]", oid))
        fields.append(("obj_liste", oid))
    for name, value in (
        ("str", strasse),
        ("hnr", hnr),
        ("plz", plz),
        ("ort", ort),
        ("ortsteil", ortsteil),
        ("vtermin", ""),
        ("btermin", ""),
    ):
        fields.append((name, value))
    return fields


def _search_settings(args: Any) -> dict[str, Any]:
    config = load_config()
    land = _resolve_land(args, config)
    if getattr(args, "bis", None) and getattr(args, "in_tagen", None) is not None:
        raise UsageError(
            "--bis und --in-tagen sind nicht kombinierbar",
            hint="Nächster Schritt: nur einen der beiden Zeiträume angeben.",
        )
    ort = args.ort or ""
    plz = args.plz or ""
    begriff = " ".join(args.suchbegriff or []).strip()
    if begriff:
        if args.ort or args.plz:
            raise UsageError(
                "Suchbegriff und --ort/--plz sind nicht kombinierbar",
                hint="Nächster Schritt: entweder positional oder per Option angeben.",
            )
        if re.fullmatch(r"\d{5}", begriff):
            plz = begriff
        else:
            ort = begriff
    if not ort and not plz and not begriff:
        ort = config.get("ort", "")
        plz = config.get("plz", "")
    gericht = args.gericht or config.get("gericht", "")

    objekt_raw = list(args.objekt or [])
    if not objekt_raw and config.get("objekt"):
        objekt_raw = [config["objekt"]]
    objekt_aliases = resolve_objects(objekt_raw)

    min_raw = args.min_wert if args.min_wert is not None else config.get("min-wert")
    max_raw = args.max_wert if args.max_wert is not None else config.get("max-wert")
    min_wert = parse_money(min_raw, option="--min-wert") if min_raw else None
    max_wert = parse_money(max_raw, option="--max-wert") if max_raw else None
    if min_wert is not None and max_wert is not None and min_wert > max_wert:
        raise UsageError(
            "--min-wert ist größer als --max-wert",
            hint="Nächster Schritt: Grenzen tauschen oder eine weglassen.",
        )

    today = today_from_env()
    von = parse_date_input(args.von, option="--von") if args.von else None
    bis = parse_date_input(args.bis, option="--bis") if args.bis else None
    if args.in_tagen is not None:
        if args.in_tagen < 0:
            raise UsageError(
                "--in-tagen muss 0 oder größer sein",
                hint="Nächster Schritt: eine positive Tageszahl angeben.",
            )
        von = today
        bis = today + dt.timedelta(days=args.in_tagen)
    if von is not None and bis is not None and von > bis:
        raise UsageError(
            "--von liegt nach --bis",
            hint="Nächster Schritt: Zeitraum korrigieren.",
        )

    sortierung = (args.sortierung or config.get("sortierung") or "termin").lower()
    if sortierung not in {"termin", "wert"}:
        raise UsageError(
            f"Unbekannte Sortierung: {sortierung!r}",
            hint="Nächster Schritt: `termin` oder `wert` wählen.",
        )
    limit = args.limit
    if limit is not None and limit < 1:
        raise UsageError(
            "--limit muss mindestens 1 sein",
            hint="Nächster Schritt: positive Zahl angeben.",
        )
    return {
        "config": config,
        "land": land,
        "ort": ort,
        "plz": plz,
        "strasse": args.strasse or "",
        "hnr": args.hnr or "",
        "ortsteil": args.ortsteil or "",
        "gericht": gericht,
        "objekt_aliases": objekt_aliases,
        "objekt_ids": object_ids(objekt_aliases),
        "min_wert": min_wert,
        "max_wert": max_wert,
        "von": von,
        "bis": bis,
        "sortierung": sortierung,
        "limit": limit,
        "in_tagen": args.in_tagen,
        "today": today,
    }


def _run_search(client: Client, settings: dict[str, Any]) -> list[dict[str, Any]]:
    land = settings["land"]
    ger_id = "0"
    ger_name = "-- Alle Amtsgerichte --"
    if settings["gericht"]:
        ger_name, ger_id = _resolve_gericht(client, land, settings["gericht"])
    fields = build_search_fields(
        land=land,
        ger_id=ger_id,
        ger_name=ger_name,
        ort=settings["ort"],
        plz=settings["plz"],
        strasse=settings["strasse"],
        hnr=settings["hnr"],
        ortsteil=settings["ortsteil"],
        objekte=settings["objekt_ids"],
    )
    filter_fn = _make_filter(
        min_wert=settings["min_wert"],
        max_wert=settings["max_wert"],
        von=settings["von"],
        bis=settings["bis"],
        objekt_aliases=settings["objekt_aliases"],
    )
    collected = client.collect(
        fields,
        land,
        filter_fn=filter_fn,
        limit=settings["limit"],
        termin_sort=settings["sortierung"] == "termin",
    )
    treffer = [item for item in collected if filter_fn(item)]
    _sort(treffer, settings["sortierung"])
    if settings["limit"] is not None:
        treffer = treffer[: settings["limit"]]
    return _finalize(treffer, settings["today"])


def format_search_text(treffer: list[dict[str, Any]], land: str) -> str:
    count = len(treffer)
    suffix = "e" if count != 1 else ""
    lines = [f"{count} Termin{suffix} in {land_name(land)}"]
    for index, item in enumerate(treffer, 1):
        wert = (
            format_euro(item["verkehrswert"])
            if item.get("verkehrswert") is not None
            else "Verkehrswert unbekannt"
        )
        lines.append(
            f"{index}) {item.get('termin_text') or 'Termin unbekannt'} · "
            f"{item.get('gericht') or 'Amtsgericht unbekannt'} · "
            f"{item.get('objektart') or 'Objekt unbekannt'} · {wert}"
        )
        second = " · ".join(
            part for part in (item.get("aktenzeichen"), item.get("adresse")) if part
        )
        if second:
            lines.append(f"   {second}")
    return "\n".join(lines)


def cmd_suche(args: Any) -> int:
    settings = _search_settings(args)
    with Client() as client:
        treffer = _run_search(client, settings)
    if use_json(args):
        emit_json(
            {
                "unterkommando": "suche",
                "land": settings["land"],
                "anzahl": len(treffer),
                "treffer": treffer,
            }
        )
    else:
        print(format_search_text(treffer, settings["land"]))
    return 0


def _compact(value: str) -> str:
    return re.sub(r"\s+", "", ascii_fold(value or ""))


def _matches_keyword(item: dict[str, Any], keyword: str) -> bool:
    needle = _compact(keyword)
    if not needle:
        return False
    haystack = " ".join(
        str(item.get(key) or "")
        for key in ("aktenzeichen", "gericht", "objektart", "adresse")
    )
    return needle in _compact(haystack)


def _keyword_treffer(
    client: Client, land: str, keyword: str
) -> list[dict[str, Any]]:
    fields = build_search_fields(
        land=land,
        ger_id="0",
        ger_name="-- Alle Amtsgerichte --",
        ort="",
        plz="",
        strasse="",
        hnr="",
        ortsteil="",
        objekte=[],
    )
    collected = client.collect(fields, land)
    return [item for item in collected if _matches_keyword(item, keyword)]


def _verfahren_from_id(
    client: Client, land: str, zvg_id: str, today: dt.date
) -> dict[str, Any]:
    text = client.get_detail(land, zvg_id)
    verfahren = parse_detail(text, land, zvg_id, client.base_url)
    _finalize([verfahren], today)
    return verfahren


def _resolve_verfahren(
    client: Client, args: Any, land: str, today: dt.date
) -> dict[str, Any]:
    raw = str(args.kennung).strip()
    if "/" in raw:
        left, right = raw.split("/", 1)
        if left.strip().lower() in LAND_NAMES and right.strip().isdigit():
            return _verfahren_from_id(
                client, left.strip().lower(), right.strip(), today
            )
    if raw.isdigit():
        return _verfahren_from_id(client, land, raw, today)

    treffer = _keyword_treffer(client, land, raw)
    if not treffer:
        raise NotFoundError(
            "nicht gefunden",
            hint=f"Nächster Schritt: `zvg suche {raw} --land {land}`",
        )
    if len(treffer) > 1:
        if getattr(args, "erster", False):
            selected = treffer[0]
        else:
            labels = [
                f"{item.get('aktenzeichen') or item['id']} · "
                f"{item.get('gericht') or ''} · {item.get('adresse') or ''}"
                for item in treffer
            ]
            selected = _choose(treffer, labels, was=raw)
    else:
        selected = treffer[0]
    return _verfahren_from_id(client, selected["land"], selected["zvg_id"], today)


def format_detail_text(verfahren: dict[str, Any]) -> str:
    lines: list[str] = []
    gericht = str(verfahren.get("gericht") or "")
    if gericht:
        short = gericht[len("Amtsgericht ") :] if gericht.startswith("Amtsgericht ") else gericht
        lines.append(f"Amtsgericht: {short}")
    if verfahren.get("aktenzeichen"):
        lines.append(f"Aktenzeichen: {verfahren['aktenzeichen']}")
    if verfahren.get("termin_text"):
        line = f"Termin: {verfahren['termin_text']}"
        days = verfahren.get("resttage")
        if isinstance(days, int):
            if days > 0:
                line += f", noch {days} Tag" if days == 1 else f", noch {days} Tage"
            elif days == 0:
                line += ", heute"
            else:
                line += ", vergangen"
        lines.append(line)
    werte = verfahren.get("verkehrswerte") or []
    if werte:
        if len(werte) == 1:
            lines.append(f"Verkehrswert: {format_euro(werte[0], 2)}")
        else:
            parts = [
                f"{chr(ord('a') + index)}) {format_euro(value, 2)}"
                for index, value in enumerate(werte)
            ]
            lines.append("Verkehrswert: " + " / ".join(parts))
    if verfahren.get("objektart"):
        lines.append(f"Objekt: {verfahren['objektart']}")
    if verfahren.get("adresse"):
        lines.append(f"Lage: {verfahren['adresse']}")
    if verfahren.get("grundbuch"):
        lines.append(f"Grundbuch: {verfahren['grundbuch']}")
    if verfahren.get("beschreibung"):
        lines.append(f"Beschreibung: {verfahren['beschreibung']}")
    if verfahren.get("ort_der_versteigerung"):
        lines.append(
            f"Ort der Versteigerung: {verfahren['ort_der_versteigerung']}"
        )
    for anhang in verfahren.get("anhaenge") or []:
        lines.append(f"Anhang: {anhang.get('name')}")
    return "\n".join(lines)


def cmd_zeige(args: Any) -> int:
    config = load_config()
    land = _resolve_land(args, config)
    today = today_from_env()
    with Client() as client:
        verfahren = _resolve_verfahren(client, args, land, today)
    if use_json(args):
        emit_json({"unterkommando": "zeige", "verfahren": verfahren})
    else:
        print(format_detail_text(verfahren))
    return 0


def cmd_gerichte(args: Any) -> int:
    config = load_config()
    land = _resolve_land(args, config)
    with Client() as client:
        info = parse_form(client.get_form(use_cache=True))
    gerichte = info.gerichte.get(land, [])
    if not gerichte:
        raise NotFoundError(
            f"Keine Amtsgerichte für {land_name(land)} gefunden",
            hint="Nächster Schritt: anderes Bundesland mit --land wählen.",
        )
    if use_json(args):
        emit_json(
            {
                "unterkommando": "gerichte",
                "land": land,
                "gerichte": [
                    {"name": name, "id": gericht_id}
                    for name, gericht_id in gerichte
                ],
            }
        )
    else:
        for name, _ in gerichte:
            print(name)
    return 0


def _ics_escape(value: str) -> str:
    text = str(value or "")
    text = text.replace("\\", "\\\\")
    text = text.replace(";", "\\;").replace(",", "\\,")
    text = text.replace("\r\n", "\\n").replace("\n", "\\n")
    return text


def _ics_datetime(value: dt.datetime) -> str:
    return value.strftime("%Y%m%dT%H%M%S")


def build_ics(verfahren: dict[str, Any]) -> str:
    termin = None
    if verfahren.get("termin"):
        try:
            termin = dt.datetime.fromisoformat(str(verfahren["termin"]))
        except ValueError:
            termin = None
    if termin is None:
        raise NotFoundError(
            "Termin fehlt, Kalendereintrag nicht möglich",
            hint="Nächster Schritt: `zvg zeige <Kennung>` prüfen.",
        )
    ende = termin + dt.timedelta(hours=1)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    aktenzeichen = str(verfahren.get("aktenzeichen") or verfahren.get("id") or "")
    summary = f"Zwangsversteigerung {aktenzeichen}".strip()
    location = (
        verfahren.get("ort_der_versteigerung")
        or verfahren.get("adresse")
        or verfahren.get("gericht")
        or ""
    )
    description_parts = [
        f"Amtsgericht: {verfahren.get('gericht') or ''}",
        f"Aktenzeichen: {aktenzeichen}",
        f"Verkehrswert: {format_euro(verfahren['verkehrswert'], 2)}"
        if verfahren.get("verkehrswert") is not None
        else "",
        f"Objekt: {verfahren.get('objektart') or ''}",
        f"Lage: {verfahren.get('adresse') or ''}",
    ]
    description = "\n".join(part for part in description_parts if part.strip())
    uid = f"{verfahren.get('land')}-{verfahren.get('zvg_id')}@zvg-cli"
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//zvg-cli//DE",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{stamp}",
        f"DTSTART;TZID=Europe/Berlin:{_ics_datetime(termin)}",
        f"DTEND;TZID=Europe/Berlin:{_ics_datetime(ende)}",
        f"SUMMARY:{_ics_escape(summary)}",
        f"LOCATION:{_ics_escape(location)}",
        f"DESCRIPTION:{_ics_escape(description)}",
        f"URL:{_ics_escape(verfahren.get('url') or '')}",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(lines) + "\r\n"


def cmd_kalender(args: Any) -> int:
    config = load_config()
    land = _resolve_land(args, config)
    today = today_from_env()
    with Client() as client:
        verfahren = _resolve_verfahren(client, args, land, today)
    ics = build_ics(verfahren)
    if getattr(args, "json", False):
        emit_json({"unterkommando": "kalender", "ics": ics})
    else:
        sys.stdout.write(ics)
    return 0


def _state_dir() -> "Path":
    from pathlib import Path
    import os

    base = os.environ.get("XDG_STATE_HOME")
    root = Path(base) if base else Path.home() / ".local" / "state"
    return root / "zvg-cli"


def _watch_path(settings: dict[str, Any]) -> "Path":
    import hashlib
    from pathlib import Path

    canonical = {
        "land": settings["land"],
        "ort": settings["ort"],
        "plz": settings["plz"],
        "strasse": settings["strasse"],
        "hnr": settings["hnr"],
        "ortsteil": settings["ortsteil"],
        "gericht": settings["gericht"],
        "objekt": settings["objekt_aliases"],
        "min_wert": settings["min_wert"],
        "max_wert": settings["max_wert"],
        "in_tagen": settings.get("in_tagen"),
        "von": (
            None
            if settings.get("in_tagen") is not None
            else (settings["von"].isoformat() if settings["von"] else None)
        ),
        "bis": (
            None
            if settings.get("in_tagen") is not None
            else (settings["bis"].isoformat() if settings["bis"] else None)
        ),
        "sortierung": settings["sortierung"],
        "limit": settings["limit"],
    }
    digest = hashlib.sha256(
        json.dumps(canonical, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    return _state_dir() / f"{digest}.json"


def _load_watch(path: "Path") -> set[str] | None:
    import os

    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise UsageError(
            f"Watch-Zustand nicht lesbar: {path}",
            hint="Nächster Schritt: Datei prüfen oder mit --reset neu anlegen.",
        ) from exc
    try:
        data = json.loads(raw)
    except ValueError:
        return None
    ids = data.get("ids") if isinstance(data, dict) else None
    if not isinstance(ids, list):
        return None
    return {str(item) for item in ids}


def _save_watch(path: "Path", ids: list[str]) -> None:
    import os

    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    payload = {"ids": sorted(ids), "ts": dt.datetime.now(dt.timezone.utc).isoformat()}
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.chmod(path, 0o600)


def cmd_watch(args: Any) -> int:
    settings = _search_settings(args)
    with Client() as client:
        treffer = _run_search(client, settings)
    ids = [str(item["id"]) for item in treffer]
    path = _watch_path(settings)
    previous = None if getattr(args, "reset", False) else _load_watch(path)
    if previous is None:
        _save_watch(path, ids)
        if use_json(args):
            emit_json(
                {
                    "unterkommando": "watch",
                    "modus": "ausgangsstand",
                    "anzahl": len(treffer),
                    "treffer": treffer,
                }
            )
        else:
            print(f"Ausgangsstand gespeichert: {len(treffer)} Termine")
            print("Beim nächsten Aufruf werden nur neue Termine angezeigt.")
        return 0

    neue = [item for item in treffer if str(item["id"]) not in previous]
    _save_watch(path, ids)
    if use_json(args):
        emit_json(
            {
                "unterkommando": "watch",
                "modus": "neu",
                "anzahl": len(neue),
                "treffer": neue,
            }
        )
    elif neue:
        print(format_search_text(neue, settings["land"]))
    else:
        print("Keine neuen Termine seit dem letzten Aufruf.")
    return 0


def cmd_config(args: Any) -> int:
    from .config import ALLOWED_KEYS, save_config, validate_value

    values = load_config()
    key = getattr(args, "schluessel", None)
    value = getattr(args, "wert", None)
    if key is None:
        if use_json(args):
            emit_json({"unterkommando": "config", "werte": values})
        elif values:
            for name in sorted(values):
                print(f"{name} = {values[name]}")
        else:
            print("Keine gespeicherten Werte.")
        return 0
    if key not in ALLOWED_KEYS:
        raise UsageError(
            f"Unbekannter Konfigurationsschlüssel: {key!r}",
            hint=f"Nächster Schritt: einen dieser Schlüssel wählen: {', '.join(sorted(ALLOWED_KEYS))}",
        )
    if value is None:
        if key in values:
            if use_json(args):
                emit_json(
                    {"unterkommando": "config", "schluessel": key, "wert": values[key]}
                )
            else:
                print(values[key])
        else:
            if use_json(args):
                emit_json(
                    {"unterkommando": "config", "schluessel": key, "wert": None}
                )
            else:
                print("nicht gesetzt")
        return 0
    normalized = validate_value(key, value)
    values[key] = normalized
    save_config(values)
    if use_json(args):
        emit_json({"unterkommando": "config", "werte": values})
    else:
        print(f"{key} = {normalized}")
    return 0
