"""Fehlertypen mit festen Exit-Codes für zvg."""

from __future__ import annotations

from typing import Any


class ZvgError(Exception):
    """Basisfehler; jede Klasse hat genau einen Exit-Code."""

    exit_code = 1

    def __init__(
        self,
        message: str,
        *,
        hint: str | None = None,
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint
        self.details = details


class NotFoundError(ZvgError):
    exit_code = 1


class UsageError(ZvgError):
    exit_code = 2


class SourceError(ZvgError):
    exit_code = 3


class AccessDeniedError(ZvgError):
    exit_code = 4
