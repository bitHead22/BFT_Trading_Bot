"""
cli.py — CLI entry point for the Binance Futures Testnet Trading Bot.

Usage:
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
    python cli.py --symbol BTCUSDT --side BUY --type LIMIT  --quantity 0.001 --price 30000
    python cli.py --symbol BTCUSDT --side SELL --type STOP  --quantity 0.001 --price 28000 --stop-price 28500
    python cli.py --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --mock

Framework : Typer (argument parsing) + Rich (terminal UX)
"""

from __future__ import annotations

import io
import os
import random
import sys
import time
from typing import Optional

# Force UTF-8 output on Windows to avoid CP1252 codec issues
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import typer
from dotenv import load_dotenv
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from bot.client import BinanceAPIError, BinanceClient, NetworkError
from bot.logging_config import get_logger
from bot.orders import _normalise_response as _normalise
from bot.orders import place_limit_order, place_market_order, place_stop_limit_order
from bot.validators import ValidationError, validate_order_params

# Bootstrap
load_dotenv()
logger = get_logger("cli")
app = typer.Typer(
    name="trading-bot",
    help="Binance Futures Testnet Trading Bot -- place MARKET, LIMIT, and STOP-LIMIT orders.",
    rich_markup_mode="rich",
)
console = Console(highlight=False)


# Mock response builder

def _build_mock_response(
    order_type: str,
    symbol: str,
    side: str,
    quantity: float,
    price: Optional[float],
    stop_price: Optional[float],
) -> dict:
    """
    Return a realistic mock Binance order response for demonstration/testing.
    Mirrors exactly what the real API returns so all downstream code paths run.
    """
    order_id = random.randint(4_000_000_000, 4_999_999_999)
    ts = int(time.time() * 1000)
    client_order_id = f"x-MOCK{order_id}"

    # Simulate a realistic BTC price if none given
    mock_price = price or 105_432.10

    if order_type == "MARKET":
        status = "FILLED"
        avg_price = str(round(mock_price, 2))
        executed_qty = str(quantity)
        limit_price = "0"
        s_price = "0"
    else:
        status = "NEW"
        avg_price = "0"
        executed_qty = "0"
        limit_price = str(price) if price else "0"
        s_price = str(stop_price) if stop_price else "0"

    raw = {
        "orderId": order_id,
        "symbol": symbol.upper(),
        "status": status,
        "clientOrderId": client_order_id,
        "price": limit_price,
        "avgPrice": avg_price,
        "origQty": str(quantity),
        "executedQty": executed_qty,
        "cumQty": executed_qty,
        "cumQuote": str(round(float(executed_qty) * float(avg_price if avg_price != "0" else limit_price or "0"), 5)),
        "timeInForce": "GTC",
        "type": order_type,
        "side": side.upper(),
        "positionSide": "BOTH",
        "stopPrice": s_price,
        "workingType": "CONTRACT_PRICE",
        "origType": order_type,
        "updateTime": ts,
    }

    logger.info(
        "[MOCK] %s %s order simulated | orderId=%s status=%s executedQty=%s avgPrice=%s",
        side.upper(), order_type, order_id, status, executed_qty, avg_price,
    )
    return raw




# Helpers 

def _get_client() -> BinanceClient:
    """Load API credentials from environment and return a configured client."""
    api_key = os.getenv("BINANCE_API_KEY", "").strip()
    secret_key = os.getenv("BINANCE_SECRET_KEY", "").strip()

    if not api_key or not secret_key:
        console.print(
            Panel(
                "[bold red]API credentials not found![/bold red]\n\n"
                "Please create a [bold].env[/bold] file with:\n"
                "  [yellow]BINANCE_API_KEY=your_key[/yellow]\n"
                "  [yellow]BINANCE_SECRET_KEY=your_secret[/yellow]",
                title="[red]Configuration Error[/red]",
                border_style="red",
            )
        )
        raise typer.Exit(code=1)

    return BinanceClient(api_key, secret_key)


def _render_request_summary(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float],
    stop_price: Optional[float],
    time_in_force: str,
    mock: bool = False,
) -> None:
    """Print a Rich table summarising the order request before submission."""
    side_colour = "green" if side.upper() == "BUY" else "red"
    title = "[bold bright_cyan]Order Request Summary[/bold bright_cyan]"
    if mock:
        title += "  [bold yellow][MOCK MODE][/bold yellow]"

    table = Table(
        title=title,
        box=box.ROUNDED,
        border_style="bright_blue",
        header_style="bold bright_white on navy_blue",
        show_lines=True,
    )
    table.add_column("Field", style="bold cyan", no_wrap=True)
    table.add_column("Value", style="bright_white")

    table.add_row("Symbol", f"[bold]{symbol.upper()}[/bold]")
    table.add_row("Side", f"[bold {side_colour}]{side.upper()}[/bold {side_colour}]")
    table.add_row("Order Type", f"[bold magenta]{order_type.upper()}[/bold magenta]")
    table.add_row("Quantity", str(quantity))

    if price is not None:
        table.add_row("Limit Price", f"{price:,.8f}")
    if stop_price is not None:
        table.add_row("Stop Price (trigger)", f"{stop_price:,.8f}")
    if order_type.upper() in ("LIMIT", "STOP"):
        table.add_row("Time in Force", time_in_force)

    console.print()
    console.print(table)
    console.print()


def _render_order_response(result: dict) -> None:
    """Print a Rich table with the Binance order response details."""
    status = result.get("status", "N/A")
    status_colour = {
        "FILLED": "bold green",
        "NEW": "bold yellow",
        "PARTIALLY_FILLED": "bold yellow",
        "CANCELED": "bold red",
        "REJECTED": "bold red",
        "EXPIRED": "dim",
    }.get(status, "white")

    table = Table(
        title="[bold green]Order Response[/bold green]",
        box=box.ROUNDED,
        border_style="green",
        header_style="bold bright_white on dark_green",
        show_lines=True,
    )
    table.add_column("Field", style="bold cyan", no_wrap=True)
    table.add_column("Value", style="bright_white")

    table.add_row("Order ID",        str(result["orderId"]))
    table.add_row("Client Order ID", str(result["clientOrderId"]))
    table.add_row("Symbol",          str(result["symbol"]))
    table.add_row("Side",            str(result["side"]))
    table.add_row("Type",            str(result["type"]))
    table.add_row("Status",          f"[{status_colour}]{status}[/{status_colour}]")
    table.add_row("Orig Qty",        str(result["origQty"]))
    table.add_row("Executed Qty",    str(result["executedQty"]))
    table.add_row("Avg Price",       str(result["avgPrice"]))

    if result["price"] not in ("N/A", "0", "0.00000000"):
        table.add_row("Limit Price", str(result["price"]))
    if result["stopPrice"] not in ("N/A", "0", "0.00000000"):
        table.add_row("Stop Price",  str(result["stopPrice"]))
    if result["timeInForce"] != "N/A":
        table.add_row("Time in Force", str(result["timeInForce"]))

    console.print()
    console.print(table)


def _render_error(title: str, message: str) -> None:
    console.print(
        Panel(
            f"[bold red]{message}[/bold red]",
            title=f"[red]ERROR: {title}[/red]",
            border_style="red",
        )
    )


# Commands 

@app.command()
def place(
    symbol: str = typer.Option(
        ..., "--symbol", "-s",
        help="Trading pair symbol, e.g. BTCUSDT",
        metavar="SYMBOL",
    ),
    side: str = typer.Option(
        ..., "--side",
        help="Order side: BUY or SELL",
        metavar="BUY|SELL",
    ),
    order_type: str = typer.Option(
        ..., "--type", "-t",
        help="Order type: MARKET, LIMIT, or STOP",
        metavar="MARKET|LIMIT|STOP",
    ),
    quantity: float = typer.Option(
        ..., "--quantity", "-q",
        help="Amount of base asset to trade (e.g. 0.001 for BTC)",
        metavar="QTY",
    ),
    price: Optional[float] = typer.Option(
        None, "--price", "-p",
        help="Limit price -- required for LIMIT and STOP orders",
        metavar="PRICE",
    ),
    stop_price: Optional[float] = typer.Option(
        None, "--stop-price",
        help="Trigger price -- required for STOP orders",
        metavar="STOP_PRICE",
    ),
    time_in_force: str = typer.Option(
        "GTC", "--tif",
        help="Time in force: GTC (default), IOC, FOK, GTX",
        metavar="TIF",
    ),
    confirm: bool = typer.Option(
        False, "--yes", "-y",
        help="Skip confirmation prompt and place the order immediately",
    ),
    mock: bool = typer.Option(
        False, "--mock",
        help="Simulate order locally without hitting the API (for testing/demo)",
    ),
):
    """
    Place a MARKET, LIMIT, or STOP-LIMIT order on Binance Futures Testnet.
    """
    console.rule("[bold bright_cyan]Binance Futures Testnet Trading Bot[/bold bright_cyan]")

    _render_request_summary(
        symbol=symbol, side=side, order_type=order_type,
        quantity=quantity, price=price, stop_price=stop_price,
        time_in_force=time_in_force, mock=mock,
    )

    if not confirm:
        confirmed = typer.confirm("  Proceed with placing this order?", default=True)
        if not confirmed:
            console.print("[yellow]Order cancelled by user.[/yellow]\n")
            raise typer.Exit(code=0)

    order_type_upper = order_type.strip().upper()
    logger.info(
        "CLI place command | symbol=%s side=%s type=%s qty=%s price=%s stopPrice=%s mock=%s",
        symbol, side, order_type_upper, quantity, price, stop_price, mock,
    )

    # MOCK PATH
    if mock:
        console.print()
        with console.status("[bold yellow]Simulating order (mock mode)...[/bold yellow]", spinner="dots"):
            time.sleep(1.2)  # realistic pause
            try:
                # Still runs full validation
                validate_order_params(
                    symbol=symbol, side=side, order_type=order_type,
                    quantity=quantity, price=price, stop_price=stop_price,
                    time_in_force=time_in_force,
                )
                raw = _build_mock_response(
                    order_type=order_type_upper, symbol=symbol, side=side,
                    quantity=quantity, price=price, stop_price=stop_price,
                )
                result = _normalise(raw)
            except ValidationError as exc:
                logger.warning("Validation failed | field=%s message=%s", exc.field, exc.message)
                _render_error(f"Validation Error -- {exc.field}", exc.message)
                raise typer.Exit(code=1)

        _render_order_response(result)
        console.print(
            Panel(
                f"[bold green]Order simulated successfully (mock mode)![/bold green]\n"
                f"Order ID: [bold]{result['orderId']}[/bold]  |  Status: [bold]{result['status']}[/bold]",
                border_style="green",
            )
        )
        console.print()
        return

    # LIVE PATH
    try:
        client = _get_client()
    except typer.Exit:
        raise

    with console.status("[bold yellow]Sending order to Binance Testnet...[/bold yellow]", spinner="dots"):
        try:
            if order_type_upper == "MARKET":
                result = place_market_order(client=client, symbol=symbol, side=side, quantity=quantity)
            elif order_type_upper == "LIMIT":
                result = place_limit_order(client=client, symbol=symbol, side=side,
                                           quantity=quantity, price=price, time_in_force=time_in_force)
            elif order_type_upper == "STOP":
                result = place_stop_limit_order(client=client, symbol=symbol, side=side,
                                                quantity=quantity, price=price,
                                                stop_price=stop_price, time_in_force=time_in_force)
            else:
                _render_error("Invalid Order Type",
                              f"'{order_type}' is not supported. Use MARKET, LIMIT, or STOP.")
                raise typer.Exit(code=1)

        except ValidationError as exc:
            logger.warning("Validation failed | field=%s message=%s", exc.field, exc.message)
            _render_error(f"Validation Error -- {exc.field}", exc.message)
            raise typer.Exit(code=1)

        except BinanceAPIError as exc:
            logger.error("API error | code=%s message=%s", exc.code, exc.message)
            _render_error(f"Binance API Error (code {exc.code})", exc.message)
            raise typer.Exit(code=1)

        except NetworkError as exc:
            logger.error("Network error: %s", exc)
            _render_error("Network Error", str(exc))
            raise typer.Exit(code=1)

        except Exception as exc:
            logger.exception("Unexpected error: %s", exc)
            _render_error("Unexpected Error", str(exc))
            raise typer.Exit(code=1)

    _render_order_response(result)
    console.print(
        Panel(
            f"[bold green]Order placed successfully![/bold green]\n"
            f"Order ID: [bold]{result['orderId']}[/bold]  |  "
            f"Status: [bold]{result['status']}[/bold]",
            border_style="green",
        )
    )
    console.print()


# Entry point

if __name__ == "__main__":
    app()
