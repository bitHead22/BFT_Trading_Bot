# Binance Futures Demo Trading Bot

A clean, structured Python CLI application for placing orders on the **Binance Futures Demo Trading API** (`demo-fapi.binance.com`).

Supports **MARKET**, **LIMIT**, and **STOP-LIMIT** orders with rich terminal output, structured logging, and robust error handling.

---

## Quick Start (Evaluators)

> Run these commands in order. No Binance account needed — use `--mock` to simulate all order types locally.

```bash
# 1. Enter the project directory
cd BFT_Trading_Bot

# 2. Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up credentials  (skip if testing with --mock)
copy .env.example .env          # then open .env and paste your demo-fapi keys

# 5. See all options
python cli.py --help

# --- LIVE ORDERS (requires demo.binance.com API key in .env) ---

# MARKET buy
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --yes

# LIMIT sell
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 110000 --yes

# STOP-LIMIT sell  (trigger must be below current market price)
python cli.py --symbol BTCUSDT --side SELL --type STOP --quantity 0.001 --price 59000 --stop-price 60000 --yes

# --- MOCK MODE (no API key required — simulates full flow locally) ---

python cli.py --symbol BTCUSDT --side BUY  --type MARKET --quantity 0.001 --mock
python cli.py --symbol BTCUSDT --side SELL --type LIMIT  --quantity 0.001 --price 110000 --mock
python cli.py --symbol BTCUSDT --side SELL --type STOP   --quantity 0.001 --price 59000 --stop-price 60000 --mock

# 6. View the log file
type logs\trading_bot.log       # Windows
# cat logs/trading_bot.log      # macOS / Linux
```

---

## Features

| Feature | Details |
|---|---|
| Order types | MARKET, LIMIT, STOP-LIMIT |
| Sides | BUY and SELL |
| CLI framework | [Typer](https://typer.tiangolo.com/) with `--help` auto-generation |
| Terminal UX | [Rich](https://rich.readthedocs.io/) — coloured tables, spinners, panels |
| Logging | Structured file logging (`logs/trading_bot.log`) with console output |
| Error handling | Validation errors, API errors, and network failures all caught and displayed cleanly |
| HTTP client | Raw `requests` + HMAC-SHA256 signing (no third-party SDK) |
| Mock mode | `--mock` flag to simulate any order locally without hitting the API |

---

## Project Structure

```
BFT_Trading_Bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Binance REST client + HMAC signing
│   ├── orders.py          # Order placement logic (MARKET / LIMIT / STOP-LIMIT)
│   ├── validators.py      # Input validation
│   └── logging_config.py  # Logging setup (rotating file + Rich console)
├── cli.py                 # CLI entry point (Typer + Rich)
├── logs/
│   └── trading_bot.log    # Auto-created on first run
├── .env                   # Your credentials (gitignored)
├── .env.example           # Credentials template
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Setup

### 1. Get a Binance Demo Trading API key

1. Go to [https://demo.binance.com](https://demo.binance.com) and log in with your **Binance account**
2. Navigate to **Profile → API Management** (or go directly to [https://demo.binance.com/en/my/settings/api-management](https://demo.binance.com/en/my/settings/api-management))
3. Click **Create API**, give it a name, and enable:
   - **Enable Reading**
   - **Enable Spot & Margin & Stock Trading**
4. Copy both the **API Key** and **Secret Key** — you'll use them in Step 3

> **Note:** These are **paper trading** keys with no real money. They only work on `demo-fapi.binance.com` and cannot access the live Binance exchange.

### 2. Install dependencies

```bash
# Create and activate a virtual environment (recommended)
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

# Install packages
pip install -r requirements.txt
```

### 3. Configure credentials

```bash
copy .env.example .env          # Windows
# cp .env.example .env          # macOS / Linux
```

Edit `.env`:

```env
BINANCE_API_KEY=your_demo_api_key_here
BINANCE_SECRET_KEY=your_demo_secret_here
```

> **Never commit `.env` to version control.** It is already listed in `.gitignore`.

---

## How to Run

### Get help

```bash
python cli.py --help
```

### Place a MARKET order

```bash
# Buy 0.001 BTC at market price
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# Sell 0.002 BTC at market price (skip confirmation prompt)
python cli.py --symbol BTCUSDT --side SELL --type MARKET --quantity 0.002 --yes
```

### Place a LIMIT order

```bash
# Buy 0.001 BTC with a limit price of 30,000 USDT (GTC)
python cli.py --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.001 --price 30000

# Sell 0.001 BTC at 110,000 USDT (IOC)
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 110000 --tif IOC
```

### Place a STOP-LIMIT order *(Bonus)*

```bash
# STOP-LIMIT SELL: triggers at 60,000, executes limit at 59,000
# (trigger price must be below current market for a SELL STOP)
python cli.py --symbol BTCUSDT --side SELL --type STOP --quantity 0.001 --price 59000 --stop-price 60000
```

### Simulate any order without API access (mock mode)

```bash
# Runs full validation + UX + logging without hitting the API
python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --mock
python cli.py --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 110000 --mock
python cli.py --symbol BTCUSDT --side SELL --type STOP --quantity 0.001 --price 59000 --stop-price 60000 --mock
```

---

## Sample Output

```
────────────── Binance Futures Testnet Trading Bot ──────────────

 Order Request Summary
+------------+---------+
| Field      | Value   |
+------------+---------+
| Symbol     | BTCUSDT |
| Side       | BUY     |
| Order Type | MARKET  |
| Quantity   | 0.001   |
+------------+---------+

  Proceed with placing this order? [Y/n]:

  Sending order to Binance Demo API...

 Order Response
+-----------------+------------------------+
| Field           | Value                  |
+-----------------+------------------------+
| Order ID        | 14492981006            |
| Client Order ID | MGTD4ejPPFKJblm5KBjByy |
| Symbol          | BTCUSDT                |
| Side            | BUY                    |
| Type            | MARKET                 |
| Status          | NEW                    |
| Orig Qty        | 0.0010                 |
+-----------------+------------------------+

+---------------------------------------------+
| Order placed successfully!                  |
| Order ID: 14492981006  |  Status: NEW       |
+---------------------------------------------+
```

---

## Log File

All API interactions are logged to `logs/trading_bot.log`. Example entries:

```
2026-06-08 16:11:05 | INFO  | bot.orders | Submitting MARKET BUY | BTCUSDT qty=0.001
2026-06-08 16:11:05 | DEBUG | bot.client | REQUEST  POST https://demo-fapi.binance.com/fapi/v1/order | params={...}
2026-06-08 16:11:06 | DEBUG | bot.client | RESPONSE POST ... | status=200 body={...}
2026-06-08 16:11:06 | INFO  | bot.orders | MARKET order placed successfully | orderId=14492981006 status=NEW
```

Log files rotate at **5 MB** with **3 backups** kept. `DEBUG` entries (full request/response bodies) go to file only — the console only shows `INFO` and above.

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| Missing required field (e.g. price for LIMIT) | Validation error panel shown; order not sent |
| Negative or zero quantity | Validation error with clear message |
| Invalid symbol / side / type | Validation error with allowed values listed |
| Binance API rejects order | API error code and message displayed |
| No internet / API unreachable | Network error message; logged to file |
| Missing `.env` credentials | Configuration error panel with instructions |

---

## Assumptions

1. **Demo API only** — `BASE_URL` is hard-coded to `https://demo-fapi.binance.com` (Binance Futures Demo Trading). To point at a different environment, update `BASE_URL` in `bot/client.py`.
2. **USDT-M futures** — all orders target the USDT-margined futures market (FAPI endpoints).
3. **No position management** — the bot places orders only; it does not manage open positions, leverage, or margin.
4. **Quantity precision** — quantity is submitted with up to 8 decimal places; Binance may reject if the symbol's `stepSize` is coarser. Use values like `0.001` for BTCUSDT.
5. **STOP order routing** — as of Binance's 2025-12-09 migration, `STOP` orders are sent to `POST /fapi/v1/algoOrder` with `algoType=CONDITIONAL` and `triggerPrice`. Using `/fapi/v1/order` for conditional orders returns error `-4120`.
6. **SELL STOP trigger price** — for a SELL STOP order, `--stop-price` must be **below** the current market price. If it is above, Binance returns `-2021: Order would immediately trigger`.
7. **Demo keys are paper-trading only** — keys from `demo.binance.com` are not valid on the live Binance exchange and carry no real funds.

---

## Requirements

```
requests>=2.31.0
typer[all]>=0.12.0
rich>=13.7.0
python-dotenv>=1.0.0
```

Python **3.10+** required (uses `X | Y` union type syntax).
