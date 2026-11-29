"""Objektart-Aliase und clientseitige Trefferfilter."""

from __future__ import annotations

from .errors import UsageError
from .util import ascii_fold

ALIASES: dict[str, dict[str, object]] = {
    "reihenhaus": {"ids": ["1"], "needles": ["reihenhaus"]},
    "doppelhaus": {"ids": ["2"], "needles": ["doppelhaus"]},
    "doppelhaushaelfte": {"ids": ["2"], "needles": ["doppelhaus"]},
    "einfamilienhaus": {"ids": ["3"], "needles": ["einfamilienhaus"]},
    "haus": {
        "ids": ["1", "2", "3", "4", "8"],
        "needles": ["haus"],
    },
    "mehrfamilienhaus": {"ids": ["4"], "needles": ["mehrfamilienhaus"]},
    "wohnung": {"ids": ["5", "6", "7"], "needles": ["eigentumswohnung"]},
    "eigentumswohnung": {"ids": ["5", "6", "7"], "needles": ["eigentumswohnung"]},
    "wohn-und-geschaeftshaus": {"ids": ["8"], "needles": ["geschaeftshaus"]},
    "geschaeftshaus": {"ids": ["8"], "needles": ["geschaeftshaus"]},
    "garage": {"ids": ["9"], "needles": ["garage"]},
    "grundstueck": {"ids": ["15"], "needles": ["grundstueck"]},
    "baugrundstueck": {"ids": ["15"], "needles": ["grundstueck"]},
    "gewerbe": {"ids": [], "needles": ["gewerblich", "gewerbe"]},
    "sonstiges": {"ids": [], "needles": ["sonstiges"]},
}


def normalize_alias(value: str) -> str:
    text = ascii_fold(str(value).strip())
    return text.replace(" ", "-").replace("_", "-")


def resolve_objects(values: list[str] | None) -> list[str]:
    resolved: list[str] = []
    for value in values or []:
        key = normalize_alias(value)
        if key not in ALIASES:
            known = ", ".join(sorted(ALIASES))
            raise UsageError(
                f"Unbekannte Objektart: {value!r}",
                hint=f"Nächster Schritt: eine dieser Objektarten wählen: {known}",
            )
        if key not in resolved:
            resolved.append(key)
    return resolved


def object_ids(aliases: list[str]) -> list[str]:
    ids: list[str] = []
    for alias in aliases:
        for value in ALIASES[alias]["ids"]:  # type: ignore[index]
            if value not in ids:
                ids.append(str(value))
    return ids


def matches_object(objektart: str, aliases: list[str]) -> bool:
    if not aliases:
        return True
    label = ascii_fold(objektart or "")
    for alias in aliases:
        for needle in ALIASES[alias]["needles"]:  # type: ignore[index]
            if str(needle) in label:
                return True
    return False
