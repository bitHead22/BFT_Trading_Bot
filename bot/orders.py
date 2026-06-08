"""
orders.py — Order placement logic for Binance Futures Testnet.

Provides three order functions:
  - place_market_order
  - place_limit_order
  - place_stop_limit_order  (Bonus)

Each function:
  1. Validates parameters via validators.py
  2. Delegates to the BinanceClient
  3. Returns a normalized response dict
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from bot.logging_config import get_logger
from bot.validators import validate_order_params

if TYPE_CHECKING:
    from bot.client import BinanceClient

logger = get_logger(__name__)


# Response normaliser

def _normalise_response(raw: dict) -> dict:
    """
    Extract a consistent set of fields from the raw Binance order response.

    Handles both:
      - Standard order responses  (orderId, stopPrice, clientOrderId ...)
      - Algo order responses      (algoId, triggerPrice, clientAlgoId ...)
        returned by POST /fapi/v1/algoOrder (used for STOP/STOP_MARKET etc.
        after Binance's 2025-12-09 migration to the Algo Service).

    Missing fields default to 'N/A' so downstream code never KeyErrors.
    """
    # Algo orders use algoId / clientAlgoId / algoStatus / triggerPrice.
    return {
        "orderId":       raw.get("algoId",        raw.get("orderId",      "N/A")),
        "symbol":        raw.get("symbol",         "N/A"),
        "side":          raw.get("side",           "N/A"),
        "type":          raw.get("orderType",      raw.get("type",        "N/A")),
        "status":        raw.get("algoStatus",     raw.get("status",      "N/A")),
        "origQty":       raw.get("quantity",       raw.get("origQty",     "N/A")),
        "executedQty":   raw.get("executedQty",    "N/A"),
        "avgPrice":      raw.get("avgPrice",       "N/A"),
        "price":         raw.get("price",          "N/A"),
        "stopPrice":     raw.get("triggerPrice",   raw.get("stopPrice",   "N/A")),
        "timeInForce":   raw.get("timeInForce",    "N/A"),
        "updateTime":    raw.get("updateTime",     "N/A"),
        "clientOrderId": raw.get("clientAlgoId",   raw.get("clientOrderId", "N/A")),
        "_raw": raw,
    }


# Order functions

def place_market_order(
    client: "BinanceClient",
    symbol: str,
    side: str,
    quantity: float | str,
) -> dict:
    """
    Place a MARKET order.

    Args:
        client:   Configured BinanceClient instance.
        symbol:   Trading pair, e.g. 'BTCUSDT'.
        side:     'BUY' or 'SELL'.
        quantity: Amount of base asset to trade.

    Returns:
        Normalised order response dict.
    """
    params = validate_order_params(
        symbol=symbol,
        side=side,
        order_type="MARKET",
        quantity=quantity,
    )

    logger.info(
        "Submitting MARKET %s | %s qty=%s",
        params["side"],
        params["symbol"],
        params["quantity"],
    )

    raw = client.place_order(**params)
    result = _normalise_response(raw)

    logger.info(
        "MARKET order placed successfully | orderId=%s status=%s executedQty=%s avgPrice=%s",
        result["orderId"],
        result["status"],
        result["executedQty"],
        result["avgPrice"],
    )
    return result


def place_limit_order(
    client: "BinanceClient",
    symbol: str,
    side: str,
    quantity: float | str,
    price: float | str,
    time_in_force: str = "GTC",
) -> dict:
    """
    Place a LIMIT order.

    Args:
        client:         Configured BinanceClient instance.
        symbol:         Trading pair, e.g. 'BTCUSDT'.
        side:           'BUY' or 'SELL'.
        quantity:       Amount of base asset.
        price:          Limit price.
        time_in_force:  GTC (default), IOC, FOK, or GTX.

    Returns:
        Normalised order response dict.
    """
    params = validate_order_params(
        symbol=symbol,
        side=side,
        order_type="LIMIT",
        quantity=quantity,
        price=price,
        time_in_force=time_in_force,
    )

    logger.info(
        "Submitting LIMIT %s | %s qty=%s price=%s tif=%s",
        params["side"],
        params["symbol"],
        params["quantity"],
        params["price"],
        params["timeInForce"],
    )

    raw = client.place_order(**params)
    result = _normalise_response(raw)

    logger.info(
        "LIMIT order placed successfully | orderId=%s status=%s",
        result["orderId"],
        result["status"],
    )
    return result


def place_stop_limit_order(
    client: "BinanceClient",
    symbol: str,
    side: str,
    quantity: float | str,
    price: float | str,
    stop_price: float | str,
    time_in_force: str = "GTC",
) -> dict:
    """
    Place a STOP-LIMIT order (Bonus feature).

    The order triggers when the market price reaches `stop_price`,
    then places a LIMIT order at `price`.

    Args:
        client:      Configured BinanceClient instance.
        symbol:      Trading pair, e.g. 'BTCUSDT'.
        side:        'BUY' or 'SELL'.
        quantity:    Amount of base asset.
        price:       Limit price (executed after trigger).
        stop_price:  Trigger price.
        time_in_force: GTC (default), IOC, FOK, GTX.

    Returns:
        Normalised order response dict.
    """
    params = validate_order_params(
        symbol=symbol,
        side=side,
        order_type="STOP",
        quantity=quantity,
        price=price,
        stop_price=stop_price,
        time_in_force=time_in_force,
    )

    # Binance migrated STOP orders to the Algo Service (2025-12-09).
    # The /fapi/v1/algoOrder endpoint requires algoType=CONDITIONAL and
    # uses 'triggerPrice' instead of 'stopPrice'.
    stop_price_val = params.pop("stopPrice", str(stop_price))
    algo_params = {
        **params,
        "algoType": "CONDITIONAL",
        "triggerPrice": stop_price_val,
    }

    logger.info(
        "Submitting STOP-LIMIT %s | %s qty=%s price=%s triggerPrice=%s tif=%s",
        algo_params["side"],
        algo_params["symbol"],
        algo_params["quantity"],
        algo_params["price"],
        algo_params["triggerPrice"],
        algo_params["timeInForce"],
    )

    raw = client.place_order(**algo_params)
    result = _normalise_response(raw)

    logger.info(
        "STOP-LIMIT order placed successfully | algoId=%s status=%s",
        result["orderId"],
        result["status"],
    )
    return result
