"""
Order placement logic.

This layer sits between the CLI and the raw BinanceClient.
It handles:
  - Pre-flight validation via the validators module
  - Delegating to BinanceClient
  - Formatting the response for human-readable output
  - Centralised error handling / logging
"""

from __future__ import annotations

from typing import Optional

from .client import BinanceClient, BinanceClientError
from .logging_config import get_logger
from .validators import validate_all

log = get_logger("orders")


# ------------------------------------------------------------------
# Response formatting
# ------------------------------------------------------------------

def format_order_summary(params: dict) -> str:
    """Format validated input params as a readable request summary."""
    lines = [
        "=" * 55,
        "  ORDER REQUEST SUMMARY",
        "=" * 55,
        f"  Symbol     : {params['symbol']}",
        f"  Side       : {params['side']}",
        f"  Type       : {params['order_type']}",
        f"  Quantity   : {params['quantity']}",
    ]
    if params.get("price"):
        lines.append(f"  Price      : {params['price']}")
    if params.get("stop_price"):
        lines.append(f"  Stop Price : {params['stop_price']}")
    lines.append("=" * 55)
    return "\n".join(lines)


def format_order_response(resp: dict) -> str:
    """
    Format Binance order response as a readable result block.
    Handles both regular orders (orderId/status) and algo orders
    (algoId/algoStatus/triggerPrice) transparently.
    """
    # Detect algo order response by presence of 'algoId'
    is_algo = "algoId" in resp

    if is_algo:
        lines = [
            "=" * 55,
            "  ORDER RESPONSE  [Algo / Conditional Order]",
            "=" * 55,
            f"  Algo ID    : {resp.get('algoId', 'N/A')}",
            f"  Status     : {resp.get('algoStatus', 'N/A')}",
            f"  Symbol     : {resp.get('symbol', 'N/A')}",
            f"  Side       : {resp.get('side', 'N/A')}",
            f"  Type       : {resp.get('orderType', resp.get('type', 'N/A'))}",
            f"  Quantity   : {resp.get('quantity', 'N/A')}",
            f"  Trigger $  : {resp.get('triggerPrice', 'N/A')}",
            f"  Client ID  : {resp.get('clientAlgoId', 'N/A')}",
            "=" * 55,
        ]
    else:
        lines = [
            "=" * 55,
            "  ORDER RESPONSE",
            "=" * 55,
            f"  Order ID   : {resp.get('orderId', 'N/A')}",
            f"  Status     : {resp.get('status', 'N/A')}",
            f"  Symbol     : {resp.get('symbol', 'N/A')}",
            f"  Side       : {resp.get('side', 'N/A')}",
            f"  Type       : {resp.get('type', 'N/A')}",
            f"  Qty Filled : {resp.get('executedQty', '0')}",
            f"  Avg Price  : {resp.get('avgPrice') or resp.get('price') or 'N/A'}",
            f"  Client OID : {resp.get('clientOrderId', 'N/A')}",
            "=" * 55,
        ]
    return "\n".join(lines)


# ------------------------------------------------------------------
# Core order function
# ------------------------------------------------------------------

def place_order(
    client: BinanceClient,
    symbol: str,
    side: str,
    order_type: str,
    quantity: str,
    price: Optional[str] = None,
    stop_price: Optional[str] = None,
) -> int:
    """
    Validate inputs, place an order, and print formatted output.

    Returns:
        0 on success, 1 on failure.
    """
    # --- Validate ---
    try:
        params = validate_all(
            symbol=symbol,
            side=side,
            order_type=order_type,
            quantity=quantity,
            price=price,
            stop_price=stop_price,
        )
    except ValueError as exc:
        log.error("Validation failed: %s", exc)
        print(f"\n[ERROR] Validation failed: {exc}\n")
        return 1

    # --- Print request summary ---
    print(format_order_summary(params))

    # --- Place order ---
    try:
        response = client.place_order(
            symbol=params["symbol"],
            side=params["side"],
            order_type=params["order_type"],
            quantity=params["quantity"],
            price=params.get("price"),
            stop_price=params.get("stop_price"),
        )
    except BinanceClientError as exc:
        log.error("Order placement failed | %s", exc)
        print(f"\n[FAILED] Order rejected by Binance: {exc.message} (code {exc.code})\n")
        return 1
    except Exception as exc:
        log.exception("Unexpected error placing order")
        print(f"\n[FAILED] Unexpected error: {exc}\n")
        return 1

    # --- Print response ---
    print(format_order_response(response))
    print("\n[SUCCESS] Order placed successfully!\n")
    # Handle both regular orders (orderId/status) and algo orders (algoId/algoStatus)
    log.info(
        "Order placed | id=%s status=%s symbol=%s side=%s type=%s qty=%s",
        response.get("orderId") or response.get("algoId"),
        response.get("status") or response.get("algoStatus"),
        response.get("symbol"),
        response.get("side"),
        response.get("type") or response.get("orderType"),
        response.get("executedQty") or response.get("quantity"),
    )
    return 0
