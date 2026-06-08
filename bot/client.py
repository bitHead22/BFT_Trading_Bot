"""
client.py — Low-level Binance Futures Testnet REST client.

Handles:
  - HMAC-SHA256 request signing
  - Timestamp synchronisation
  - HTTP execution via requests
  - Custom exception mapping
"""

import hashlib
import hmac
import time
from typing import Any
from urllib.parse import urlencode

import requests

from bot.logging_config import get_logger

logger = get_logger(__name__)

BASE_URL = "https://demo-fapi.binance.com"
RECV_WINDOW = 5000  # ms


# Custom Exceptions

class BinanceAPIError(Exception):
    """Raised when Binance returns a non-2xx response or an error payload."""

    def __init__(self, code: int, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"Binance API Error [{code}]: {message}")


class NetworkError(Exception):
    """Raised on connection timeouts or unreachable host."""
    pass


#  Client 

class BinanceClient:
    """
    Thin wrapper around the Binance Futures Testnet REST API.

    All signed endpoints automatically attach timestamp and HMAC signature.
    """

    def __init__(self, api_key: str, secret_key: str) -> None:
        self.api_key = api_key
        self.secret_key = secret_key
        self.session = requests.Session()
        self.session.headers.update(
            {
                "X-MBX-APIKEY": self.api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            }
        )

    # Internal helpers 

    def _sign(self, params: dict) -> dict:
        """Attach timestamp and HMAC-SHA256 signature to a params dict."""
        params["timestamp"] = int(time.time() * 1000)
        params["recvWindow"] = RECV_WINDOW
        query_string = urlencode(params)
        signature = hmac.new(
            self.secret_key.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    def _request(
        self,
        method: str,
        path: str,
        params: dict | None = None,
        signed: bool = False,
    ) -> Any:
        """
        Execute an HTTP request and return the parsed JSON body.

        Raises BinanceAPIError or NetworkError on failure.
        """
        params = params or {}
        if signed:
            params = self._sign(params)

        url = f"{BASE_URL}{path}"

        logger.debug(
            "REQUEST  %s %s | params=%s",
            method.upper(),
            url,
            {k: v for k, v in params.items() if k != "signature"},
        )

        try:
            if method.upper() == "GET":
                response = self.session.get(url, params=params, timeout=10)
            elif method.upper() == "POST":
                response = self.session.post(url, data=params, timeout=10)
            elif method.upper() == "DELETE":
                response = self.session.delete(url, params=params, timeout=10)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
        except requests.exceptions.ConnectionError as exc:
            logger.error("Network connection error: %s", exc)
            raise NetworkError(f"Cannot reach Binance Testnet: {exc}") from exc
        except requests.exceptions.Timeout as exc:
            logger.error("Request timed out: %s", exc)
            raise NetworkError(f"Request timed out after 10s: {exc}") from exc

        logger.debug(
            "RESPONSE %s %s | status=%d body=%s",
            method.upper(),
            url,
            response.status_code,
            response.text[:500],  # truncate large payloads
        )

        # Attempt JSON parse
        try:
            data = response.json()
        except ValueError:
            raise BinanceAPIError(-1, f"Non-JSON response: {response.text[:200]}")

        # Binance error payload: {"code": <negative int>, "msg": "..."}
        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            code = data["code"]
            msg = data.get("msg", "Unknown error")
            logger.error("Binance API error %d: %s", code, msg)
            raise BinanceAPIError(code, msg)

        if not response.ok:
            raise BinanceAPIError(response.status_code, response.text[:200])

        return data

    # Public API methods

    def get_server_time(self) -> int:
        """Return Binance server time in milliseconds."""
        data = self._request("GET", "/fapi/v1/time")
        return data["serverTime"]

    def get_exchange_info(self, symbol: str) -> dict:
        """
        Return symbol metadata from Binance exchangeInfo.
        Includes filters like LOT_SIZE (stepSize, minQty) and PRICE_FILTER.
        """
        data = self._request("GET", "/fapi/v1/exchangeInfo", params={"symbol": symbol.upper()})
        symbols = data.get("symbols", [])
        for s in symbols:
            if s["symbol"] == symbol.upper():
                return s
        raise BinanceAPIError(-1, f"Symbol '{symbol}' not found in exchangeInfo.")

    def place_order(self, **params) -> dict:
        """
        Place a new futures order.

        Required params vary by order type:
          MARKET : symbol, side, type, quantity
          LIMIT  : symbol, side, type, quantity, price, timeInForce
          STOP   : symbol, side, type, quantity, price, stopPrice, timeInForce
        """
        logger.info(
            "Placing %s %s order on %s | qty=%s price=%s stopPrice=%s",
            params.get("side"),
            params.get("type"),
            params.get("symbol"),
            params.get("quantity"),
            params.get("price", "N/A"),
            params.get("stopPrice", "N/A"),
        )
        # As of 2025-12-09, Binance migrated conditional orders to the Algo Service.
        # STOP / STOP_MARKET / TAKE_PROFIT / TAKE_PROFIT_MARKET / TRAILING_STOP_MARKET
        # must be placed via POST /fapi/v1/algoOrder instead of /fapi/v1/order.
        # Using /fapi/v1/order for these types returns error -4120.
        _ALGO_ORDER_TYPES = {
            "STOP", "STOP_MARKET", "TAKE_PROFIT",
            "TAKE_PROFIT_MARKET", "TRAILING_STOP_MARKET",
        }
        order_type = str(params.get("type", "")).upper()
        if order_type in _ALGO_ORDER_TYPES:
            return self._request("POST", "/fapi/v1/algoOrder", params=params, signed=True)
        return self._request("POST", "/fapi/v1/order", params=params, signed=True)

    def get_order(self, symbol: str, order_id: int) -> dict:
        """Fetch the current state of a previously placed order."""
        return self._request(
            "GET",
            "/fapi/v1/order",
            params={"symbol": symbol.upper(), "orderId": order_id},
            signed=True,
        )
