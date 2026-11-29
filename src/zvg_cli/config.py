"""Konfiguration unter XDG_CONFIG_HOME/zvg-cli/config.json (0600)."""

from __future__ import annotations

import json
import os
from pathlib import Path

from .errors import UsageError
from .filters import normalize_alias, resolve_objects
from .util import LAND_NAMES, parse_money

ALLOWED_KEYS = {
    "land",
    "ort",
    "plz",
    "gericht",
    "objekt",
    "max-wert",
    "min-wert",
    "sortierung",
}


def config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base) if base else Path.home() / ".config"
    return root / "zvg-cli" / "config.json"


def load_config() -> dict[str, str]:
    path = config_path()
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    except OSError as exc:
        raise UsageError(
            f"Konfiguration nicht lesbar: {path}",
            hint="Nächster Schritt: Rechte der Config-Datei prüfen.",
        ) from exc
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise UsageError(
            f"Konfiguration ist kein gültiges JSON: {path}",
            hint="Nächster Schritt: `zvg config` prüfen oder Datei entfernen.",
        ) from exc
    if not isinstance(data, dict):
        raise UsageError(
            "Konfiguration muss ein JSON-Objekt sein",
            hint="Nächster Schritt: Datei entfernen und neu setzen.",
        )
    result: dict[str, str] = {}
    for key, value in data.items():
        if key in ALLOWED_KEYS and isinstance(value, str):
            result[key] = value
    return result


def save_config(values: dict[str, str]) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    path.write_text(
        json.dumps(values, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    os.chmod(path, 0o600)


def validate_value(key: str, value: str) -> str:
    if key not in ALLOWED_KEYS:
        raise UsageError(
            f"Unbekannter Konfigurationsschlüssel: {key!r}",
            hint=f"Nächster Schritt: einen dieser Schlüssel wählen: {', '.join(sorted(ALLOWED_KEYS))}",
        )
    text = str(value).strip()
    if not text:
        raise UsageError(
            f"Leerer Wert für {key}",
            hint="Nächster Schritt: einen Wert angeben.",
        )
    if key == "land":
        if text not in LAND_NAMES:
            raise UsageError(
                f"Unbekanntes Bundesland: {text!r}",
                hint=f"Nächster Schritt: Kürzel wählen: {', '.join(sorted(LAND_NAMES))}",
            )
        return text
    if key == "sortierung":
        if text not in {"termin", "wert"}:
            raise UsageError(
                f"Unbekannte Sortierung: {text!r}",
                hint="Nächster Schritt: `termin` oder `wert` wählen.",
            )
        return text
    if key in {"min-wert", "max-wert"}:
        parse_money(text, option=key)
        return text
    if key == "objekt":
        resolve_objects([text])
        return normalize_alias(text)
    return text
