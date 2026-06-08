# Binance Futures Testnet Trading Bot

A clean, production-structured Python CLI for placing orders on the **Binance Futures Testnet (USDT-M)**.

---

## Features

| Feature | Details |
|---|---|
| Order types | MARKET, LIMIT, STOP\_MARKET (bonus) |
| Sides | BUY and SELL |
| CLI | `argparse`-based with subcommands: `place`, `account`, `open-orders` |
| Logging | Rotating file handler (`logs/trading_bot.log`) at DEBUG level; console at WARNING |
| Error handling | Input validation, Binance API errors, network failures |
| Code structure | Separated `client.py`, `orders.py`, `validators.py`, `logging_config.py`, `cli.py` |

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # HMAC signing, HTTP layer, retry logic
│   ├── orders.py          # Order placement + response formatting
│   ├── validators.py      # Input validation (raises ValueError on bad input)
│   └── logging_config.py  # Rotating file + console logging setup
├── cli.py                 # argparse CLI entry point
├── logs/
│   └── trading_bot.log    # Auto-created on first run
├── README.md
└── requirements.txt
```

---

## Setup

### 1. Get Testnet credentials

1. Go to [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in with GitHub
3. Click **API Key** → copy your key and secret

### 2. Clone and install

```bash
git clone https://github.com/<your-username>/trading-bot.git
cd trading_bot
python -m venv env
source env/bin/activate        # Windows: env\Scripts\activate
pip install -r requirements.txt
```

### 3. Set credentials as environment variables

```bash
# Linux / macOS
export BINANCE_API_KEY=your_api_key_here
export BINANCE_API_SECRET=your_api_secret_here

# Windows (PowerShell)
$env:BINANCE_API_KEY="your_api_key_here"
$env:BINANCE_API_SECRET="your_api_secret_here"
```

---

## Usage

All commands are run from the project root:

```bash
python cli.py <command> [options]
```

### Place a MARKET order

```bash
# Bash
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# PowerShell
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

### Place a LIMIT order

```bash
# Bash
python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3200

# PowerShell
python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3200
```

### Place a STOP_MARKET order (bonus order type)

```bash
# Bash
python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 100000

# PowerShell
python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.001 --stop-price 100000
```

### View account balances

```bash
python cli.py account
```

### List open orders

```bash
# Bash
python cli.py open-orders --symbol BTCUSDT

# PowerShell
python cli.py open-orders --symbol BTCUSDT
```

### Help

```bash
python cli.py --help
python cli.py place --help
```

---

## Example Output

```
=======================================================
  ORDER REQUEST SUMMARY
=======================================================
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.001
=======================================================

=======================================================
  ORDER RESPONSE
=======================================================
  Order ID   : 4751923011
  Status     : FILLED
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Qty Filled : 0.001
  Avg Price  : 104352.50
  Client OID : web_a3Lkc8mN92dXzQ7P
=======================================================

[SUCCESS] Order placed successfully!
```

---

## Logging

Logs are written to `logs/trading_bot.log` automatically.

- **File**: DEBUG level — every request, response body (first 500 chars), and error
- **Console**: WARNING level only — keeps your terminal clean during normal runs
- **Rotation**: 5 MB per file, 3 backups kept

Example log entries:
```
2025-06-08T10:14:01 | INFO     | trading_bot.client | BinanceClient initialised | base_url=https://testnet.binancefuture.com
2025-06-08T10:14:01 | DEBUG    | trading_bot.client | >>> POST /fapi/v1/order | params={..., 'signature': '***'}
2025-06-08T10:14:02 | DEBUG    | trading_bot.client | <<< HTTP 200 | POST /fapi/v1/order | body={...}
2025-06-08T10:14:02 | INFO     | trading_bot.orders | Order placed | orderId=4751923011 status=FILLED
```

API signatures are always redacted (`***`) in log output.

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| Missing API credentials | Clear message + exit before any API call |
| Invalid symbol / side / type | Validation error printed, nothing sent to API |
| Missing price for LIMIT | Validation error with specific message |
| Binance API rejection (e.g. `-1121 Invalid symbol`) | Error code and message printed |
| Network timeout / connection error | Exception caught, error printed, logged |

---

## Assumptions

- The bot targets the **USDT-M Futures Testnet** only (`https://testnet.binancefuture.com`).
- Quantity precision must match the symbol's lot size filter. If Binance rejects with `-1111 Precision is over the maximum`, reduce decimal places.
- `timeInForce` defaults to `GTC` (Good Till Cancel) for LIMIT orders.
- No position mode is assumed (one-way mode). If your testnet account uses hedge mode, add `positionSide=LONG/SHORT` to the order params in `client.py`.
- The bot does **not** manage risk, position sizing, or leverage — it's a clean order interface only.

---

## Requirements

- Python 3.10+
- `requests` ≥ 2.31.0
- `urllib3` ≥ 2.0.0
