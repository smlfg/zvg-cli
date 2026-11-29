"""HTTP-Client für das Justizportal: Session, Höflichkeit, Cache, Fehler."""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import httpx

from . import __version__
from .errors import NotFoundError, SourceError, UsageError
from .html_parse import parse_form, parse_results

DEFAULT_BASE_URL = "https://www.zvg-portal.de"
USER_AGENT = f"zvg-cli/{__version__} (+https://github.com/smlfg/zvg-cli)"
CACHE_SECONDS = 600.0
MAX_PAGES = 50


def resolve_base_url(value: str | None = None) -> str:
    raw = (value or os.environ.get("ZVG_BASE_URL") or DEFAULT_BASE_URL).strip()
    parts = urlsplit(raw)
    if (
        parts.scheme not in {"http", "https"}
        or not parts.netloc
        or parts.username
        or parts.password
        or parts.query
        or parts.fragment
    ):
        raise UsageError(
            f"Ungültige Basis-URL: {raw!r}",
            hint="Nächster Schritt: ZVG_BASE_URL als http(s)-URL ohne Zugangsdaten setzen.",
        )
    return raw.rstrip("/")


def _cache_root() -> Path:
    base = os.environ.get("XDG_CACHE_HOME")
    root = Path(base) if base else Path.home() / ".cache"
    return root / "zvg-cli"


class Client:
    """Lesender Portal-Client mit Cookie-Session im Speicher."""

    def __init__(self, base_url: str | None = None) -> None:
        self.base_url = resolve_base_url(base_url)
        host = (urlsplit(self.base_url).hostname or "").lower()
        self._local = host in {"localhost", "127.0.0.1", "::1"} or host.startswith(
            "127."
        )
        self._http = httpx.Client(
            follow_redirects=False,
            timeout=httpx.Timeout(20.0),
            headers={"User-Agent": USER_AGENT},
        )
        self._session_ready = False
        self._last_request = 0.0
        self._cache_dir = _cache_root()

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "Client":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def _throttle(self) -> None:
        if self._local:
            return
        now = time.monotonic()
        wait = 1.0 - (now - self._last_request)
        if wait > 0:
            time.sleep(wait)
        self._last_request = time.monotonic()

    def _request(self, method: str, url: str, **kwargs) -> httpx.Response:
        self._throttle()
        try:
            return self._http.request(method, url, **kwargs)
        except httpx.TimeoutException as exc:
            raise SourceError(
                "Zeitüberschreitung beim Abruf des Justizportals",
                hint="Nächster Schritt: Verbindung prüfen und später erneut versuchen.",
            ) from exc
        except httpx.HTTPError as exc:
            raise SourceError(
                "Justizportal nicht erreichbar",
                hint="Nächster Schritt: Verbindung prüfen und später erneut versuchen.",
            ) from exc

    def _cache_path(self, key: str) -> Path:
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
        return self._cache_dir / f"{digest}.json"

    def _cache_read(self, key: str) -> str | None:
        path = self._cache_path(key)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict):
            return None
        try:
            stamp = float(data.get("ts", 0))
        except (TypeError, ValueError):
            return None
        if time.time() - stamp > CACHE_SECONDS:
            return None
        text = data.get("text")
        return text if isinstance(text, str) else None

    def _cache_write(self, key: str, text: str) -> None:
        try:
            self._cache_dir.mkdir(parents=True, exist_ok=True)
            os.chmod(self._cache_dir, 0o700)
            path = self._cache_path(key)
            path.write_text(
                json.dumps({"ts": time.time(), "text": text}, ensure_ascii=False),
                encoding="utf-8",
            )
            os.chmod(path, 0o600)
        except OSError:
            return

    @staticmethod
    def _is_html(response: httpx.Response) -> bool:
        return "html" in response.headers.get("content-type", "").lower()

    def get_form(self, *, use_cache: bool = True) -> str:
        url = f"{self.base_url}/index.php?button=Termine%20suchen"
        key = f"form:{url}"
        if use_cache:
            cached = self._cache_read(key)
            if cached is not None:
                return cached
        response = self._request("GET", url)
        if response.status_code != 200 or not self._is_html(response):
            raise SourceError(
                "Suchformular nicht abrufbar",
                hint="Nächster Schritt: Verbindung prüfen und später erneut versuchen.",
            )
        text = response.text
        info = parse_form(text)
        if not info.gerichte:
            raise SourceError(
                "Suchformular nicht auswertbar",
                hint="Nächster Schritt: Portal-Änderung melden: https://github.com/smlfg/zvg-cli/issues",
            )
        self._session_ready = True
        self._cache_write(key, text)
        return text

    def ensure_session(self) -> None:
        if not self._session_ready:
            self.get_form(use_cache=False)

    def search_page(self, fields: list[tuple[str, str]], page: int = 1) -> str:
        self.ensure_session()
        if page <= 1:
            url = f"{self.base_url}/index.php?button=Suchen&all=1"
        else:
            url = f"{self.base_url}/index.php?button=Suchen&seite={page}"
        referer = f"{self.base_url}/index.php?button=Termine%20suchen"
        body = urlencode(fields, doseq=True).encode("utf-8")
        response = self._request(
            "POST",
            url,
            content=body,
            headers={
                "Referer": referer,
                "Content-Type": "application/x-www-form-urlencoded",
            },
        )
        if response.status_code != 200 or not self._is_html(response):
            raise SourceError(
                "Suche nicht abrufbar",
                hint="Nächster Schritt: Verbindung prüfen und später erneut versuchen.",
            )
        text = response.text
        if "falsche Parameter" in text:
            raise SourceError(
                "Portal hat die Suchparameter abgelehnt",
                hint="Nächster Schritt: Filter prüfen oder `zvg suche --help` lesen.",
            )
        if text.strip().lower() == "error" or (
            len(text.strip()) < 20 and "Insgesamt" not in text
        ):
            raise SourceError(
                "Suche lieferte eine unerwartete Antwort",
                hint="Nächster Schritt: später erneut versuchen.",
            )
        return text

    def get_detail(self, land: str, zvg_id: str) -> str:
        self.ensure_session()
        url = (
            f"{self.base_url}/index.php?button=showZvg&zvg_id={zvg_id}"
            f"&land_abk={land}"
        )
        key = f"detail:{url}"
        cached = self._cache_read(key)
        if cached is not None:
            return cached
        referer = f"{self.base_url}/index.php?button=Suchen"
        response = self._request("GET", url, headers={"Referer": referer})
        status = response.status_code
        if status in {404, 410} or 300 <= status < 400:
            raise NotFoundError(
                "nicht gefunden",
                hint=f"Nächster Schritt: `zvg suche <Ort> --land {land}`",
            )
        if status >= 500:
            raise SourceError(
                "Justizportal meldet einen Serverfehler",
                hint="Nächster Schritt: später erneut versuchen.",
            )
        if status != 200:
            raise SourceError(
                f"Detailabruf fehlgeschlagen (HTTP {status})",
                hint="Nächster Schritt: später erneut versuchen.",
            )
        text = response.text
        if text.strip().lower() == "error" or len(text.strip()) < 20:
            raise NotFoundError(
                "nicht gefunden",
                hint=f"Nächster Schritt: `zvg suche <Ort> --land {land}`",
            )
        if not self._is_html(response):
            raise NotFoundError(
                "nicht gefunden",
                hint=f"Nächster Schritt: `zvg suche <Ort> --land {land}`",
            )
        self._cache_write(key, text)
        return text

    def collect(
        self,
        fields: list[tuple[str, str]],
        land: str,
        *,
        filter_fn=None,
        limit: int | None = None,
        termin_sort: bool = True,
    ) -> list[dict]:
        from .html_parse import next_page

        collected: list[dict] = []
        seen: set[str] = set()
        page = 1
        while True:
            text = self.search_page(fields, page)
            for item in parse_results(text, land, self.base_url):
                if item["id"] not in seen:
                    seen.add(item["id"])
                    collected.append(item)
            if filter_fn is not None:
                matched = [item for item in collected if filter_fn(item)]
            else:
                matched = collected
            if limit is not None and termin_sort and len(matched) >= limit:
                break
            following = next_page(text, page)
            if following is None or following <= page or page >= MAX_PAGES:
                break
            page = following
        return collected
