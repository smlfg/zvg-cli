"""Kleine Helfer für Datum, Geld, Text und Formatierung."""

from __future__ import annotations

import datetime as dt
import html
import re

from .errors import UsageError

LAND_NAMES = {
    "bw": "Baden-Wuerttemberg",
    "by": "Bayern",
    "be": "Berlin",
    "br": "Brandenburg",
    "hb": "Bremen",
    "hh": "Hamburg",
    "he": "Hessen",
    "mv": "Mecklenburg-Vorpommern",
    "ni": "Niedersachsen",
    "nw": "Nordrhein-Westfalen",
    "rp": "Rheinland-Pfalz",
    "sl": "Saarland",
    "sn": "Sachsen",
    "st": "Sachsen-Anhalt",
    "sh": "Schleswig-Holstein",
    "th": "Thüringen",
}

WOCHENTAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]

MONATE = {
    "januar": 1,
    "februar": 2,
    "maerz": 3,
    "märz": 3,
    "april": 4,
    "mai": 5,
    "juni": 6,
    "juli": 7,
    "august": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "dezember": 12,
}

_TAG_RE = re.compile(r"<[^>]+>")


def land_name(code: str) -> str:
    return LAND_NAMES.get(code, code.upper())


def normalize_space(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def strip_tags(value: str) -> str:
    value = re.sub(r"(?is)<(script|style).*?</\1>", " ", value)
    value = re.sub(r"(?i)<br\s*/?>", " ", value)
    value = _TAG_RE.sub(" ", value)
    value = html.unescape(value)
    value = value.replace("\xa0", " ").replace("\x80", "€")
    return normalize_space(value)


def ascii_fold(value: str) -> str:
    value = value.lower()
    for source, target in (
        ("ä", "ae"),
        ("ö", "oe"),
        ("ü", "ue"),
        ("ß", "ss"),
    ):
        value = value.replace(source, target)
    return value


def parse_date_input(value: str, *, option: str = "Datum") -> dt.date:
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
        try:
            return dt.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise UsageError(
        f"Ungültiges Datum für {option}: {value!r}",
        hint="Nächster Schritt: Datum als JJJJ-MM-TT oder TT.MM.JJJJ angeben.",
    )


def parse_money(value: str, *, option: str = "Betrag") -> float:
    text = str(value).strip().lower()
    text = text.replace("eur", "").replace("€", "").replace(" ", "")
    if not text:
        raise UsageError(
            f"Ungültiger {option}: {value!r}",
            hint="Nächster Schritt: Betrag z. B. als 250000 oder 250.000,00 angeben.",
        )
    if text.endswith(",-"):
        text = text[:-2]
    text = text.rstrip(".-,")
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    elif "," in text:
        text = text.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(?:\.\d{3})+", text):
        text = text.replace(".", "")
    try:
        number = float(text)
    except ValueError as exc:
        raise UsageError(
            f"Ungültiger {option}: {value!r}",
            hint="Nächster Schritt: Betrag z. B. als 250000 oder 250.000,00 angeben.",
        ) from exc
    if number != number or number in (float("inf"), float("-inf")):
        raise UsageError(
            f"Ungültiger {option}: {value!r}",
            hint="Nächster Schritt: endlichen Euro-Betrag angeben.",
        )
    return number


def format_euro(value: float, decimals: int = 0) -> str:
    rendered = f"{value:,.{decimals}f}"
    rendered = rendered.replace(",", "\x00").replace(".", ",").replace("\x00", ".")
    return f"{rendered} €"


def format_termin(value: dt.datetime | None) -> str:
    if value is None:
        return ""
    return f"{WOCHENTAGE[value.weekday()]} {value:%d.%m.%Y %H:%M}"


def parse_german_datetime(value: str) -> dt.datetime | None:
    text = normalize_space(html.unescape(value))
    match = re.search(
        r"(\d{1,2})\.\s*([A-Za-zÄÖÜäöüß]+)\s+(\d{4})"
        r"(?:\s*,?\s*(\d{1,2}):(\d{2}))?",
        text,
    )
    if not match:
        return None
    day = int(match.group(1))
    month_name = match.group(2).lower()
    month = MONATE.get(month_name)
    if month is None:
        return None
    year = int(match.group(3))
    hour = int(match.group(4) or 0)
    minute = int(match.group(5) or 0)
    try:
        return dt.datetime(year, month, day, hour, minute)
    except ValueError:
        return None


def today_from_env() -> dt.date:
    import os

    raw = os.environ.get("ZVG_HEUTE")
    if not raw:
        return dt.date.today()
    return parse_date_input(raw, option="ZVG_HEUTE")


def resttage(termin: dt.datetime | None, today: dt.date) -> int | None:
    if termin is None:
        return None
    return (termin.date() - today).days
