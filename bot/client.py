"""
Low-level Binance Futures Testnet client.

Responsible for:
  - HMAC-SHA256 request signing
  - Timestamp synchronisation with server time
  - HTTP request execution with retry on transient errors
  - Structured logging of every request/response/error
"""

from __future__ import annotations

import hashlib
import hmac
import time
import urllib.parse
from typing import Any, Dict, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .logging_config import get_logger, setup_logging

setup_logging()
log = get_logger("client")

BASE_URL = "https://testnet.binancefuture.com"
RECV_WINDOW = 5000  # ms

# Retry on connection errors and 5xx responses (not 4xx — those are our fault)
_retry = Retry(
    total=3,
    backoff_factor=0.5,
    status_forcelist=[500, 502, 503, 504],
    allowed_methods=["GET", "POST", "DELETE"],
)


class BinanceClientError(Exception):
    """Raised when the Binance API returns a non-2xx response."""

    def __init__(self, status_code: int, code: int, message: str):
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(f"Binance API error {code}: {message} (HTTP {status_code})")


class BinanceClient:
    """
    Thin wrapper around the Binance Futures REST API (USDT-M testnet).

    Usage:
        client = BinanceClient(api_key="...", api_secret="...")
        response = client.place_order(symbol="BTCUSDT", side="BUY", ...)
    """

    def __init__(self, api_key: str, api_secret: str, base_url: str = BASE_URL):
        if not api_key or not api_secret:
            raise ValueError("api_key and api_secret must not be empty.")
        self._api_key = api_key
        self._api_secret = api_secret
        self._base_url = base_url.rstrip("/")

        self._session = requests.Session()
        self._session.mount("https://", HTTPAdapter(max_retries=_retry))
        self._session.headers.update(
            {
                "X-MBX-APIKEY": self._api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )
        log.info("BinanceClient initialised | base_url=%s", self._base_url)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _server_time_ms(self) -> int:
        """Fetch server time to avoid timestamp drift issues."""
        try:
            resp = self._session.get(f"{self._base_url}/fapi/v1/time", timeout=5)
            resp.raise_for_status()
            return int(resp.json()["serverTime"])
        except Exception as exc:
            log.warning("Failed to fetch server time, using local time: %s", exc)
            return int(time.time() * 1000)

    def _sign(self, params: dict) -> dict:
        """Append timestamp + signature to params dict and return it."""
        params["timestamp"] = self._server_time_ms()
        params["recvWindow"] = RECV_WINDOW
        query_string = urllib.parse.urlencode(params)
        signature = hmac.new(
            self._api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[dict] = None,
        signed: bool = True,
    ) -> Any:
        """
        Execute a signed or unsigned HTTP request.
        Logs request params and full response. Raises BinanceClientError on API errors.
        """
        params = params or {}
        if signed:
            params = self._sign(params)

        url = f"{self._base_url}{endpoint}"
        log.debug(">>> %s %s | params=%s", method.upper(), endpoint, _redact(params))

        try:
            resp = self._session.request(
                method, url, data=params if method == "POST" else None,
                params=params if method != "POST" else None,
                timeout=10,
            )
        except requests.exceptions.ConnectionError as exc:
            log.error("Network connection error: %s", exc)
            raise
        except requests.exceptions.Timeout as exc:
            log.error("Request timed out: %s", exc)
            raise

        log.debug(
            "<<< HTTP %s | %s %s | body=%s",
            resp.status_code,
            method.upper(),
            endpoint,
            resp.text[:500],
        )

        try:
            data = resp.json()
        except ValueError:
            log.error("Non-JSON response: %s", resp.text)
            resp.raise_for_status()
            return {}

        if not resp.ok:
            code = data.get("code", resp.status_code)
            msg = data.get("msg", resp.reason)
            log.error("API error | code=%s msg=%s", code, msg)
            raise BinanceClientError(resp.status_code, code, msg)

        return data

    # ------------------------------------------------------------------
    # Public API methods
    # ------------------------------------------------------------------

    def get_account_info(self) -> Dict:
        """Return futures account information (balances, positions, etc.)."""
        return self._request("GET", "/fapi/v2/account")

    def get_exchange_info(self, symbol: Optional[str] = None) -> Dict:
        """Return exchange/symbol metadata."""
        params = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v1/exchangeInfo", params=params, signed=False)

    def place_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str,
        price: Optional[str] = None,
        stop_price: Optional[str] = None,
        time_in_force: str = "GTC",
    ) -> Dict:
        """
        Submit a new order to Binance Futures.

        Args:
            symbol:        e.g. 'BTCUSDT'
            side:          'BUY' | 'SELL'
            order_type:    'MARKET' | 'LIMIT' | 'STOP_MARKET'
            quantity:      Position size as a string decimal
            price:         Required for LIMIT
            stop_price:    Required for STOP_MARKET
            time_in_force: Default 'GTC' (Good Till Cancel)

        Returns:
            Raw order response dict from Binance.
        """
        params: Dict[str, Any] = {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
        }

        if order_type == "LIMIT":
            params["price"] = price
            params["timeInForce"] = time_in_force

        if order_type == "STOP_MARKET":
            params["stopPrice"] = stop_price

        log.info(
            "Placing order | symbol=%s side=%s type=%s qty=%s price=%s",
            symbol, side, order_type, quantity, price or "N/A",
        )
        if order_type == "STOP_MARKET":
            # Binance Futures API now requires STOP_MARKET via the Algo Order endpoint
            return self.place_algo_order(
                symbol=symbol,
                side=side,
                order_type=order_type,
                quantity=quantity,
                trigger_price=stop_price,
            )
        return self._request("POST", "/fapi/v1/order", params=params)

    def place_algo_order(
        self,
        symbol: str,
        side: str,
        order_type: str,
        quantity: str,
        trigger_price: Optional[str] = None,
    ) -> Dict:
        """
        Submit a conditional (algo) order to Binance Futures.

        Required for STOP_MARKET, TAKE_PROFIT_MARKET, STOP, TAKE_PROFIT,
        TRAILING_STOP_MARKET order types — these were migrated to the
        /fapi/v1/algoOrder endpoint by Binance.

        Args:
            symbol:        e.g. 'BTCUSDT'
            side:          'BUY' | 'SELL'
            order_type:    'STOP_MARKET' etc.
            quantity:      Position size as a string decimal
            trigger_price: The price that activates the order (stopPrice)
        """
        params: Dict[str, Any] = {
            "algoType": "CONDITIONAL",
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": quantity,
        }
        if trigger_price is not None:
            params["triggerPrice"] = trigger_price

        log.info(
            "Placing algo order | symbol=%s side=%s type=%s qty=%s triggerPrice=%s",
            symbol, side, order_type, quantity, trigger_price or "N/A",
        )
        return self._request("POST", "/fapi/v1/algoOrder", params=params)

    def cancel_order(self, symbol: str, order_id: int) -> Dict:
        """Cancel an open order by orderId."""
        params = {"symbol": symbol, "orderId": order_id}
        log.info("Cancelling order | symbol=%s orderId=%s", symbol, order_id)
        return self._request("DELETE", "/fapi/v1/order", params=params)

    def get_open_orders(self, symbol: Optional[str] = None) -> Dict:
        """Return list of open orders, optionally filtered by symbol."""
        params = {}
        if symbol:
            params["symbol"] = symbol
        return self._request("GET", "/fapi/v1/openOrders", params=params)


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def _redact(params: dict) -> dict:
    """Return a copy of params with the signature masked for safe logging."""
    p = dict(params)
    if "signature" in p:
        p["signature"] = "***"
    return p
