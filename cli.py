#!/usr/bin/env python3
"""
cli.py — Command-line entry point for the Binance Futures Trading Bot.

Usage examples:
  python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
  python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3000
  python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 90000

Environment variables (set before running):
  BINANCE_API_KEY     — your Testnet API key
  BINANCE_API_SECRET  — your Testnet API secret
"""

import argparse
import os
import sys

from bot.client import BinanceClient
from bot.logging_config import setup_logging
from bot.orders import place_order

# Initialise logging as early as possible
setup_logging()


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def _load_credentials() -> tuple[str, str]:
    """
    Read API credentials from environment variables.
    Exits with a friendly error if they are missing.
    """
    api_key = os.environ.get("BINANCE_API_KEY", "").strip()
    api_secret = os.environ.get("BINANCE_API_SECRET", "").strip()

    if not api_key or not api_secret:
        print(
            "\n[ERROR] Missing API credentials.\n"
            "Set the following environment variables before running:\n"
            "  export BINANCE_API_KEY=<your_key>\n"
            "  export BINANCE_API_SECRET=<your_secret>\n"
        )
        sys.exit(1)

    return api_key, api_secret


# ------------------------------------------------------------------
# Argument parser
# ------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading-bot",
        description="Binance Futures Testnet (USDT-M) Trading Bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    # ---- place ----
    place_p = subparsers.add_parser(
        "place",
        help="Place a new order on Binance Futures Testnet",
    )
    place_p.add_argument(
        "--symbol", "-s",
        required=True,
        metavar="SYMBOL",
        help="Trading pair, e.g. BTCUSDT",
    )
    place_p.add_argument(
        "--side",
        required=True,
        choices=["BUY", "SELL"],
        type=str.upper,
        metavar="SIDE",
        help="Order side: BUY or SELL",
    )
    place_p.add_argument(
        "--type", "-t",
        required=True,
        dest="order_type",
        choices=["MARKET", "LIMIT", "STOP_MARKET"],
        type=str.upper,
        metavar="TYPE",
        help="Order type: MARKET, LIMIT, or STOP_MARKET",
    )
    place_p.add_argument(
        "--quantity", "-q",
        required=True,
        metavar="QTY",
        help="Order quantity (e.g. 0.001 for BTC)",
    )
    place_p.add_argument(
        "--price", "-p",
        default=None,
        metavar="PRICE",
        help="Limit price (required for LIMIT orders)",
    )
    place_p.add_argument(
        "--stop-price",
        default=None,
        metavar="STOP_PRICE",
        dest="stop_price",
        help="Stop price (required for STOP_MARKET orders)",
    )

    # ---- account ----
    subparsers.add_parser(
        "account",
        help="Print futures account balances",
    )

    # ---- open-orders ----
    open_p = subparsers.add_parser(
        "open-orders",
        help="List open orders",
    )
    open_p.add_argument(
        "--symbol", "-s",
        default=None,
        metavar="SYMBOL",
        help="Filter by symbol (optional)",
    )

    return parser


# ------------------------------------------------------------------
# Command handlers
# ------------------------------------------------------------------

def cmd_place(args: argparse.Namespace, client: BinanceClient) -> int:
    return place_order(
        client=client,
        symbol=args.symbol,
        side=args.side,
        order_type=args.order_type,
        quantity=args.quantity,
        price=args.price,
        stop_price=args.stop_price,
    )


def cmd_account(client: BinanceClient) -> int:
    try:
        info = client.get_account_info()
        print("\n=== ACCOUNT BALANCES (non-zero) ===")
        assets = [a for a in info.get("assets", []) if float(a.get("walletBalance", 0)) > 0]
        if not assets:
            print("  No funded assets found.")
        for asset in assets:
            print(
                f"  {asset['asset']:<10} wallet={asset['walletBalance']:<16} "
                f"unrealizedPnL={asset.get('unrealizedProfit', 'N/A')}"
            )
        print()
        return 0
    except Exception as exc:
        print(f"\n[ERROR] Could not fetch account info: {exc}\n")
        return 1


def cmd_open_orders(args: argparse.Namespace, client: BinanceClient) -> int:
    try:
        orders = client.get_open_orders(symbol=args.symbol)
        if not orders:
            print("\n  No open orders.\n")
            return 0
        print(f"\n=== OPEN ORDERS ({len(orders)}) ===")
        for o in orders:
            print(
                f"  [{o['orderId']}] {o['symbol']} {o['side']} {o['type']} "
                f"qty={o['origQty']} price={o.get('price', 'N/A')} status={o['status']}"
            )
        print()
        return 0
    except Exception as exc:
        print(f"\n[ERROR] Could not fetch open orders: {exc}\n")
        return 1


# ------------------------------------------------------------------
# Main
# ------------------------------------------------------------------

def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    api_key, api_secret = _load_credentials()
    client = BinanceClient(api_key=api_key, api_secret=api_secret)

    if args.command == "place":
        exit_code = cmd_place(args, client)
    elif args.command == "account":
        exit_code = cmd_account(client)
    elif args.command == "open-orders":
        exit_code = cmd_open_orders(args, client)
    else:
        parser.print_help()
        exit_code = 1

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
