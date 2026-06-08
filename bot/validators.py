"""
Input validation for CLI arguments before they reach the API layer.
All validators raise ValueError with a human-readable message on failure.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}


def validate_symbol(symbol: str) -> str:
    """Normalise and sanity-check the trading symbol."""
    s = symbol.strip().upper()
    if not s.isalpha() or len(s) < 4:
        raise ValueError(
            f"Invalid symbol '{symbol}'. Expected an alphabetic string like 'BTCUSDT'."
        )
    return s


def validate_side(side: str) -> str:
    """Ensure side is BUY or SELL (case-insensitive)."""
    s = side.strip().upper()
    if s not in VALID_SIDES:
        raise ValueError(
            f"Invalid side '{side}'. Must be one of: {', '.join(sorted(VALID_SIDES))}."
        )
    return s


def validate_order_type(order_type: str) -> str:
    """Ensure order type is one of the supported types."""
    t = order_type.strip().upper()
    if t not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Invalid order type '{order_type}'. "
            f"Must be one of: {', '.join(sorted(VALID_ORDER_TYPES))}."
        )
    return t


def validate_quantity(quantity: str) -> str:
    """Parse and validate quantity as a positive decimal."""
    try:
        qty = Decimal(str(quantity))
    except InvalidOperation:
        raise ValueError(f"Invalid quantity '{quantity}'. Must be a positive number.")
    if qty <= 0:
        raise ValueError(f"Quantity must be greater than zero, got {quantity}.")
    return str(qty)


def validate_price(price: Optional[str], order_type: str) -> Optional[str]:
    """
    Validate price field.
    - Required only for LIMIT orders.
    - STOP_MARKET uses stop_price instead — see validate_all.
    - Must be a positive decimal if provided.
    """
    if order_type == "LIMIT":
        if price is None:
            raise ValueError(
                "Price is required for LIMIT orders. "
                "Provide it with --price."
            )
        try:
            p = Decimal(str(price))
        except InvalidOperation:
            raise ValueError(f"Invalid price '{price}'. Must be a positive number.")
        if p <= 0:
            raise ValueError(f"Price must be greater than zero, got {price}.")
        return str(p)

    # MARKET / STOP_MARKET: price is not used — silently ignore if supplied
    return None


def validate_all(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: Optional[str] = None,
    stop_price: Optional[str] = None,
) -> dict:
    """
    Run all validations and return a clean params dict.
    Raises ValueError with a descriptive message on the first failure.
    """
    params: dict = {}
    params["symbol"] = validate_symbol(symbol)
    params["side"] = validate_side(side)
    params["order_type"] = validate_order_type(order_type)
    params["quantity"] = validate_quantity(quantity)
    params["price"] = validate_price(price, params["order_type"])

    if order_type.upper() == "STOP_MARKET":
        if stop_price is None:
            raise ValueError("--stop-price is required for STOP_MARKET orders.")
        try:
            sp = Decimal(str(stop_price))
        except InvalidOperation:
            raise ValueError(f"Invalid stop price '{stop_price}'.")
        if sp <= 0:
            raise ValueError("Stop price must be greater than zero.")
        params["stop_price"] = str(sp)
    else:
        params["stop_price"] = None

    return params
