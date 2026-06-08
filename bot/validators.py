"""
validators.py — Input validation for trading bot CLI parameters.

Validates all user-supplied fields before any API call is made.
Raises ValidationError with a descriptive message on failure.
"""

from __future__ import annotations

from bot.logging_config import get_logger

logger = get_logger(__name__)

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP"}
VALID_TIF = {"GTC", "IOC", "FOK", "GTX"}


# Custom Exception

class ValidationError(Exception):
    """Raised when user-supplied input fails validation."""

    def __init__(self, field: str, message: str) -> None:
        self.field = field
        self.message = message
        super().__init__(f"[{field}] {message}")


# Individual field validators 

def validate_symbol(symbol: str) -> str:
    """Normalize and basic-validate a trading pair symbol."""
    if not symbol or not symbol.strip():
        raise ValidationError("symbol", "Symbol cannot be empty.")
    symbol = symbol.strip().upper()
    if len(symbol) < 4:
        raise ValidationError("symbol", f"'{symbol}' is too short to be a valid symbol.")
    if not symbol.endswith(("USDT", "BUSD", "BTC", "ETH", "BNB")):
        logger.warning(
            "Symbol '%s' does not end with a common quote asset. Proceeding anyway.", symbol
        )
    return symbol


def validate_side(side: str) -> str:
    """Normalize and validate order side (BUY / SELL)."""
    if not side:
        raise ValidationError("side", "Side is required.")
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValidationError(
            "side", f"'{side}' is not valid. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )
    return side


def validate_order_type(order_type: str) -> str:
    """Normalize and validate order type (MARKET / LIMIT / STOP)."""
    if not order_type:
        raise ValidationError("type", "Order type is required.")
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValidationError(
            "type",
            f"'{order_type}' is not valid. Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}.",
        )
    return order_type


def validate_quantity(quantity: float | str) -> str:
    """Validate that quantity is a positive number and return as string."""
    try:
        qty = float(quantity)
    except (TypeError, ValueError):
        raise ValidationError("quantity", f"'{quantity}' is not a valid number.")
    if qty <= 0:
        raise ValidationError("quantity", f"Quantity must be greater than zero, got {qty}.")
    # Return as string with up to 8 decimal places (Binance standard)
    return f"{qty:.8f}".rstrip("0").rstrip(".")


def validate_price(price: float | str, field_name: str = "price") -> str:
    """Validate that a price value is a positive number and return as string."""
    try:
        p = float(price)
    except (TypeError, ValueError):
        raise ValidationError(field_name, f"'{price}' is not a valid number.")
    if p <= 0:
        raise ValidationError(field_name, f"Price must be greater than zero, got {p}.")
    return f"{p:.8f}".rstrip("0").rstrip(".")


def validate_time_in_force(tif: str) -> str:
    """Validate timeInForce value."""
    tif = tif.strip().upper()
    if tif not in VALID_TIF:
        raise ValidationError(
            "timeInForce",
            f"'{tif}' is not valid. Must be one of: {', '.join(sorted(VALID_TIF))}.",
        )
    return tif


#Composite validator 

def validate_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float | str,
    price: float | str | None = None,
    stop_price: float | str | None = None,
    time_in_force: str = "GTC",
) -> dict:
    """
    Validate all order parameters in one call.

    Returns a clean dict ready to pass to client.place_order().
    Raises ValidationError on the first field that fails.
    """
    validated = {}

    validated["symbol"] = validate_symbol(symbol)
    validated["side"] = validate_side(side)
    validated["type"] = validate_order_type(order_type)
    validated["quantity"] = validate_quantity(quantity)

    order_type_clean = validated["type"]

    # LIMIT and STOP both require price and timeInForce
    if order_type_clean in ("LIMIT", "STOP"):
        if price is None:
            raise ValidationError("price", f"Price is required for {order_type_clean} orders.")
        validated["price"] = validate_price(price, "price")
        validated["timeInForce"] = validate_time_in_force(time_in_force)

    # STOP additionally requires stopPrice
    if order_type_clean == "STOP":
        if stop_price is None:
            raise ValidationError("stopPrice", "Stop price is required for STOP orders.")
        validated["stopPrice"] = validate_price(stop_price, "stopPrice")

    logger.debug("Validated order params: %s", validated)
    return validated
