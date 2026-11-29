"""HTML-Auswertung des Justizportals (Formular, Suche, Detail)."""

from __future__ import annotations

import html as html_module
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qs, urlsplit

from .errors import NotFoundError
from .util import (
    ascii_fold,
    normalize_space,
    parse_german_datetime,
    parse_money,
    strip_tags,
)

_JS_ARRAY = re.compile(
    r"BundeslandArray(Id)?\['([^']+)'\]\s*=\s*new\s+Array\((.*?)\)\s*;",
    re.S,
)
_JS_ITEM = re.compile(r"'((?:[^'\\]|\\.)*)'")
_OPTION = re.compile(
    r"(?is)<option\b[^>]*?\bvalue\s*=\s*"
    r"(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))[^>]*>(.*?)</option>"
)
_SHOW_ZVG = re.compile(
    r"(?is)<a\b(?=[^>]*button=showZvg)[^>]*?\bhref\s*=\s*"
    r"(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))[^>]*>(.*?)</a>"
)
_SHOW_ANHANG = re.compile(
    r"(?is)<a\b(?=[^>]*button=showAnhang)[^>]*?\bhref\s*=\s*"
    r"(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+))[^>]*>(.*?)</a>"
)
_MONEY = re.compile(
    r"([0-9][0-9.,]*(?:\s*,-)?)\s*(?:&euro;|€|Euro|EUR)", re.I
)
_PARAGRAPH = re.compile(r"(?is)<p\b[^>]*>(.*?)</p>")


@dataclass
class FormInfo:
    gerichte: dict[str, list[tuple[str, str]]] = field(default_factory=dict)
    land_namen: dict[str, str] = field(default_factory=dict)
    objektarten: dict[str, str] = field(default_factory=dict)


def _js_items(body: str) -> list[str]:
    values: list[str] = []
    for match in _JS_ITEM.finditer(body):
        raw = match.group(1).replace("\\'", "'").replace("\\\\", "\\")
        values.append(normalize_space(html_module.unescape(raw)))
    return values


def _option_value(match: re.Match) -> str:
    for group in (1, 2, 3):
        value = match.group(group)
        if value is not None:
            return value
    return ""


def parse_form(text: str) -> FormInfo:
    info = FormInfo()
    namen: dict[str, list[str]] = {}
    ids: dict[str, list[str]] = {}
    for match in _JS_ARRAY.finditer(text):
        is_ids = bool(match.group(1))
        code = match.group(2)
        target = ids if is_ids else namen
        target[code] = _js_items(match.group(3))
    for code, names in namen.items():
        gericht_ids = ids.get(code, [])
        info.gerichte[code] = [
            (name, gericht_ids[index] if index < len(gericht_ids) else "")
            for index, name in enumerate(names)
        ]
    for match in _OPTION.finditer(text):
        value = _option_value(match).strip()
        label = strip_tags(match.group(4))
        if len(value) == 2 and value.isalpha() and value.islower() and label:
            info.land_namen.setdefault(value, label)
    objekt_block = re.search(
        r"(?is)<select[^>]*id\s*=\s*[\"\']?obj_liste[\"\']?[^>]*>(.*?)</select>",
        text,
    )
    if objekt_block:
        for match in _OPTION.finditer(objekt_block.group(1)):
            value = _option_value(match).strip()
            label = strip_tags(match.group(4))
            if value.isdigit() and label:
                info.objektarten[value] = label
    return info


def _query_from_href(href: str) -> dict[str, list[str]]:
    return parse_qs(urlsplit(html_module.unescape(href)).query, keep_blank_values=True)


def _aktenzeichen(value: str) -> str:
    text = strip_tags(value)
    text = re.sub(r"(?i)\s*\(detailansicht\)\s*$", "", text)
    text = re.sub(r"\s*/\s*", "/", text)
    return normalize_space(text)


def _gericht(value: str) -> str:
    text = strip_tags(value)
    name = re.split(r"\s+in\s+", text, maxsplit=1)[0].strip()
    if not name:
        return ""
    if ascii_fold(name).startswith("amtsgericht"):
        return name
    return f"Amtsgericht {name}"


def _address(value: str) -> str:
    text = strip_tags(value)
    parts = [part.strip() for part in text.split(",") if part.strip()]
    if len(parts) >= 2 and re.search(r"\b\d{5}\b", parts[1]):
        return f"{parts[0]}, {parts[1]}"
    return ", ".join(parts)


def _objekt_und_adresse(value_html: str) -> tuple[str, str]:
    strong = re.search(r"(?is)<strong>(.*?)</strong>", value_html)
    if strong:
        objektart = strip_tags(strong.group(1)).rstrip(":").strip()
        rest = value_html[strong.end() :]
        return objektart, _address(rest)
    text = strip_tags(value_html)
    if ":" in text:
        objektart, rest = text.split(":", 1)
        return objektart.strip(), _address(rest)
    return text, ""


def _parse_money_match(match: re.Match) -> float | None:
    try:
        return parse_money(match.group(1))
    except Exception:  # noqa: BLE001 - unerwartete Zahl überspringen
        return None


def _money_values(value_html: str) -> list[float]:
    paragraphs = _PARAGRAPH.findall(value_html)
    if paragraphs:
        values: list[float] = []
        for paragraph in paragraphs:
            text = strip_tags(paragraph)
            matches = list(_MONEY.finditer(text))
            if not matches:
                continue
            folded = ascii_fold(text)
            if "zubehoer" in folded or "davon entfaellt" in folded:
                continue
            if "zu laufender nummer" in folded:
                for match in matches:
                    value = _parse_money_match(match)
                    if value is not None:
                        values.append(value)
                continue
            remainder = re.sub(r"[^A-Za-zÄÖÜäöüß0-9]", "", _MONEY.sub("", text))
            remainder = re.sub(r"^[a-dA-D]$", "", remainder)
            if not remainder or folded.startswith("verkehrswert"):
                for match in matches:
                    value = _parse_money_match(match)
                    if value is not None:
                        values.append(value)
        if values:
            return values
    fallback: list[float] = []
    for match in _MONEY.finditer(value_html):
        value = _parse_money_match(match)
        if value is not None:
            fallback.append(value)
    return fallback


def _href(match: re.Match) -> str:
    for group in (1, 2, 3):
        value = match.group(group)
        if value is not None:
            return value
    return ""


def _attach(text: str, base_url: str) -> list[dict[str, str]]:
    result: list[dict[str, str]] = []
    for match in _SHOW_ANHANG.finditer(text):
        href = html_module.unescape(_href(match)).strip()
        name = strip_tags(match.group(4))
        if not name:
            continue
        url = href
        if url.startswith("?"):
            url = f"{base_url}/index.php{url}"
        elif url.startswith("index.php"):
            url = f"{base_url}/{url}"
        result.append({"name": name, "url": url})
    return result


def parse_results(text: str, land: str, base_url: str) -> list[dict[str, Any]]:
    matches = list(_SHOW_ZVG.finditer(text))
    treffer: list[dict[str, Any]] = []
    for index, match in enumerate(matches):
        query = _query_from_href(_href(match))
        zvg_id = (query.get("zvg_id") or [""])[0].strip()
        if not zvg_id:
            continue
        treffer_land = (query.get("land_abk") or [land])[0].strip() or land
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        block = text[match.start() : end]

        gericht_match = re.search(
            r"(?is)Amtsgericht.*?</TD>.*?<strong>(.*?)</strong>", block
        )
        objekt_match = re.search(
            r"(?is)Objekt/Lage.*?</TD>.*?<strong>(.*?)</strong>(.*?)</TD>", block
        )
        wert_row = re.search(r"(?is)Verkehrswert.*?</TR>", block)
        termin_match = re.search(
            r"(?is)Termin</TD>\s*<TD[^>]*>(.*?)</TD>", block
        )
        objektart = ""
        adresse = ""
        if objekt_match:
            objektart, adresse = _objekt_und_adresse(
                f"<strong>{objekt_match.group(1)}</strong>{objekt_match.group(2)}"
            )
        werte = _money_values(wert_row.group(0)) if wert_row else []
        termin = (
            parse_german_datetime(strip_tags(termin_match.group(1)))
            if termin_match
            else None
        )
        treffer.append(
            {
                "id": f"{treffer_land}/{zvg_id}",
                "land": treffer_land,
                "zvg_id": zvg_id,
                "aktenzeichen": _aktenzeichen(match.group(4)),
                "gericht": _gericht(gericht_match.group(1)) if gericht_match else "",
                "objektart": objektart,
                "adresse": adresse,
                "verkehrswert": werte[0] if werte else None,
                "verkehrswerte": werte,
                "termin": termin.isoformat() if termin else None,
                "termin_text": (
                    f"{['Mo','Di','Mi','Do','Fr','Sa','So'][termin.weekday()]} "
                    f"{termin:%d.%m.%Y %H:%M}"
                    if termin
                    else ""
                ),
                "url": (
                    f"{base_url}/index.php?button=showZvg&zvg_id={zvg_id}"
                    f"&land_abk={treffer_land}"
                ),
                "anhaenge": _attach(block, base_url),
            }
        )
    return treffer


def result_total(text: str) -> int | None:
    match = re.search(r"Insgesamt\s*([\d.]+)", text)
    if not match:
        return None
    try:
        return int(match.group(1).replace(".", ""))
    except ValueError:
        return None


def next_page(text: str, current: int) -> int | None:
    candidates = {
        int(value)
        for value in re.findall(r"seite=(\d+)", html_module.unescape(text))
    }
    later = sorted(value for value in candidates if value > current)
    return later[0] if later else None


def _cell_after(text: str, label_pattern: str) -> str:
    match = re.search(
        rf"(?is){label_pattern}.*?</td>\s*<td[^>]*>(.*?)</td>", text
    )
    return match.group(1) if match else ""


def parse_detail(
    text: str, land: str, zvg_id: str, base_url: str
) -> dict[str, Any]:
    if len(text.strip()) < 20 or text.strip().lower() == "error":
        raise NotFoundError(
            "nicht gefunden",
            hint=f"Nächster Schritt: `zvg suche <Ort> --land {land}`",
        )
    gericht_match = re.search(r"(?is)Amtsgericht:\s*([^<]+?)\s+in\s+", text)
    az_match = re.search(
        r'(?is)\bid\s*=\s*["\']?anzeige["\']?.*?<strong>(.*?)</strong>', text
    )
    fields: dict[str, str] = {}
    objektart, adresse = _objekt_und_adresse(
        _cell_after(text, r"\bObjekt/Lage\b")
    )
    if objektart or adresse:
        fields["objektart"] = objektart
        fields["adresse"] = adresse
    grundbuch = _cell_after(text, r"\bGrundbuch\b")
    if grundbuch:
        fields["grundbuch"] = strip_tags(grundbuch)
    beschreibung = _cell_after(text, r"\bBeschreibung\b")
    if beschreibung:
        fields["beschreibung"] = strip_tags(beschreibung)
    ort = _cell_after(text, r"\bOrt\s+der\s+Versteigerung\b")
    if ort:
        fields["ort_der_versteigerung"] = strip_tags(ort)

    werte = _money_values(_cell_after(text, r"\bVerkehrswert[^<]*"))
    termin = parse_german_datetime(strip_tags(_cell_after(text, r"\bTermin\b")))
    gericht = _gericht(gericht_match.group(1)) if gericht_match else ""
    aktenzeichen = _aktenzeichen(az_match.group(1)) if az_match else ""
    if not aktenzeichen and not werte and not termin:
        raise NotFoundError(
            "nicht gefunden",
            hint=f"Nächster Schritt: `zvg suche <Ort> --land {land}`",
        )
    return {
        "id": f"{land}/{zvg_id}",
        "land": land,
        "zvg_id": zvg_id,
        "aktenzeichen": aktenzeichen,
        "gericht": gericht,
        "objektart": fields.get("objektart", ""),
        "adresse": fields.get("adresse", ""),
        "verkehrswert": werte[0] if werte else None,
        "verkehrswerte": werte,
        "termin": termin.isoformat() if termin else None,
        "termin_text": (
            f"{['Mo','Di','Mi','Do','Fr','Sa','So'][termin.weekday()]} "
            f"{termin:%d.%m.%Y %H:%M}"
            if termin
            else ""
        ),
        "resttage": None,
        "url": f"{base_url}/index.php?button=showZvg&zvg_id={zvg_id}&land_abk={land}",
        "anhaenge": _attach(text, base_url),
        "beschreibung": fields.get("beschreibung", ""),
        "grundbuch": fields.get("grundbuch", ""),
        "ort_der_versteigerung": fields.get("ort_der_versteigerung", ""),
    }
