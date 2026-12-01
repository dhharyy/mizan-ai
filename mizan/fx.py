"""Live exchange rates - Mizan AI's external integration.

Calls the free, public ExchangeRate-API "open access" endpoint (no account, no API key):
    GET https://open.er-api.com/v6/latest/{BASE}
    -> {"result": "success", "base_code": "USD", "time_last_update_utc": "...", "rates": {"SAR": 3.75, ...}}

Rates update once a day, so responses are cached for an hour. Every failure is raised as
FxError; the agent then tells the user the conversion is unavailable (never a made-up rate).
Attribution required by the provider: "Rates By Exchange Rate API" (https://www.exchangerate-api.com).
"""

from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from .logging_utils import setup_logging

log = setup_logging("mizan.fx")

DEFAULT_BASE_URL = "https://open.er-api.com/v6/latest"
ATTRIBUTION = {"text": "Rates By Exchange Rate API", "url": "https://www.exchangerate-api.com"}


class FxError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind  # network | unsupported_currency | api
        self.message = message

    def to_dict(self) -> dict[str, str]:
        return {"error": "exchange_rates_unavailable", "kind": self.kind, "message": self.message}


@dataclass
class Conversion:
    amount: float
    from_currency: str
    to_currency: str
    rate: float
    converted: float
    rates_updated: str
    source: str
    fetched_live: bool

    def to_dict(self) -> dict[str, Any]:
        return {**self.__dict__, "attribution": ATTRIBUTION}


class ExchangeRateClient:
    CACHE_SECONDS = 3600

    def __init__(self, base_url: str = DEFAULT_BASE_URL, timeout: float = 10.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._cache: dict[str, tuple[float, dict[str, Any]]] = {}

    def latest(self, base: str) -> tuple[dict[str, Any], bool]:
        """Return (provider response, fetched_live)."""
        base = base.upper()
        hit = self._cache.get(base)
        if hit and time.monotonic() - hit[0] < self.CACHE_SECONDS:
            return hit[1], False
        url = f"{self.base_url}/{base}"
        req = urllib.request.Request(url, headers={"User-Agent": "MizanAI-student-project/1.0", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            log.error("FX API HTTP %s", e.code)
            raise FxError("api", f"The exchange-rate service returned HTTP {e.code}.") from None
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, OSError) as e:
            log.error("FX API unreachable: %s", type(e).__name__)
            raise FxError("network", "Could not reach the exchange-rate service (network error or timeout).") from None
        except json.JSONDecodeError:
            raise FxError("api", "The exchange-rate service returned an unreadable response.") from None
        if data.get("result") != "success":
            if data.get("error-type") == "unsupported-code":
                raise FxError("unsupported_currency", f"'{base}' is not a supported currency code.")
            raise FxError("api", f"The exchange-rate service reported an error ({data.get('error-type', 'unknown')}).")
        self._cache[base] = (time.monotonic(), data)
        log.info("FX rates fetched for %s (updated %s)", base, data.get("time_last_update_utc"))
        return data, True

    def convert(self, amount: float, from_currency: str, to_currency: str) -> Conversion:
        src, dst = from_currency.upper().strip(), to_currency.upper().strip()
        data, live = self.latest(src)
        rate = data.get("rates", {}).get(dst)
        if rate is None:
            raise FxError("unsupported_currency", f"No rate from {src} to {dst}.")
        return Conversion(amount=amount, from_currency=src, to_currency=dst, rate=float(rate),
                          converted=round(amount * float(rate), 2), rates_updated=data.get("time_last_update_utc", ""),
                          source=f"{self.base_url}/{src}", fetched_live=live)
