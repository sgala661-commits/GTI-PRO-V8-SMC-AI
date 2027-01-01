
import pandas as pd

from universe import get_universe
from market_data import create_client, get_historical_candles
from indicators import calculate_indicators
from signal_engine import generate_signal


# ==========================================
# GTI PRO V8 - CASH SCANNER
# ==========================================

DEFAULT_LIMIT = 5

TIMEFRAME_MAP = {
    "5M": "FIVE_MINUTE",
    "15M": "FIFTEEN_MINUTE"
}


def calculate_trade_levels(df, signal):
    """
    Calculate indicative entry, stop loss and target.
    Uses recent candle range as a simple risk estimate.
    """

    last = df.iloc[-1]

    entry = float(last["close"])

    recent = df.tail(14)

    high = float(recent["high"].max())
    low = float(recent["low"].min())

    risk = max(
        (high - low) / 2,
        entry * 0.005
    )

    if signal == "BUY":
        stop_loss = entry - risk
        target = entry + (risk * 2)

    elif signal == "SELL":
        stop_loss = entry + risk
        target = entry - (risk * 2)

    else:
        return {
            "entry": None,
            "stop_loss": None,
            "target": None
        }

    return {
        "entry": round(entry, 2),
        "stop_loss": round(stop_loss, 2),
        "target": round(target, 2)
    }


def scan_one_stock(client, symbol, token, interval):
    """
    Scan one NSE cash stock.
    """

    df = get_historical_candles(
        client,
        str(token),
        interval=interval,
        days=5,
        exchange="NSE"
    )

    if df is None or df.empty:
        raise ValueError("No candle data received")

    df = calculate_indicators(df)

    if df is None or len(df) < 50:
        raise ValueError("Insufficient indicator data")

    result = generate_signal(df)

    last = df.iloc[-1]

    signal = result.get("signal", "WAIT")

    levels = calculate_trade_levels(
        df,
        signal
    )

    volume_average = pd.to_numeric(
        df["volume"],
        errors="coerce"
    ).tail(20).mean()

    current_volume = float(last["volume"])

    volume_ratio = (
        current_volume / volume_average
        if volume_average and volume_average > 0
        else 0
    )

    return {
        "symbol": symbol,
        "token": str(token),
        "timeframe": interval,
        "signal": signal,
        "price": round(float(last["close"]), 2),
        "ema20": round(float(last["EMA_20"]), 2),
        "ema50": round(float(last["EMA_50"]), 2),
        "rsi": round(float(last["RSI_14"]), 2),
        "vwap": round(float(last["VWAP"]), 2),
        "volume": int(current_volume),
        "volume_ratio": round(float(volume_ratio), 2),
        "buy_score": result.get("buy_score", 0),
        "sell_score": result.get("sell_score", 0),
        "reason": result.get("reason", ""),
        **levels
    }


def run_cash_scan(limit=DEFAULT_LIMIT, timeframe="5M"):
    """
    Scan a limited number of NSE cash stocks.
    No automatic orders are placed.
    """

    if timeframe not in TIMEFRAME_MAP:
        raise ValueError(
            "Invalid timeframe. Use 5M or 15M."
        )

    limit = max(1, min(int(limit), 10))

    interval = TIMEFRAME_MAP[timeframe]

    universe = get_universe()

    cash = universe.get("cash")

    if cash is None or cash.empty:
        return {
            "status": "error",
            "message": "Cash universe is empty",
            "results": []
        }

    required = ["symbol", "token"]

    for column in required:
        if column not in cash.columns:
            raise ValueError(
                f"Cash universe missing column: {column}"
            )

    stocks = (
        cash[required]
        .dropna()
        .drop_duplicates(subset=["symbol"])
        .head(limit)
    )

    client = create_client()

    results = []
    errors = []

    for _, stock in stocks.iterrows():

        symbol = str(stock["symbol"])
        token = str(stock["token"])

        try:
            result = scan_one_stock(
                client,
                symbol,
                token,
                interval
            )

            results.append(result)

        except Exception as error:
            errors.append({
                "symbol": symbol,
                "error": str(error)
            })

    results.sort(
        key=lambda item: (
            item.get("buy_score", 0),
            item.get("sell_score", 0)
        ),
        reverse=True
    )

    return {
        "status": "success",
        "scanner": "GTI PRO V8 CASH",
        "timeframe": timeframe,
        "scanned": len(results),
        "failed": len(errors),
        "buy_count": sum(
            1 for item in results
            if item["signal"] == "BUY"
        ),
        "sell_count": sum(
            1 for item in results
            if item["signal"] == "SELL"
        ),
        "wait_count": sum(
            1 for item in results
            if item["signal"] == "WAIT"
        ),
        "results": results,
        "errors": errors
    }


if __name__ == "__main__":

    print("=" * 50)
    print("GTI PRO V8 - CASH SCANNER TEST")
    print("=" * 50)

    output = run_cash_scan(
        limit=5,
        timeframe="5M"
    )

    print("Status:", output["status"])
    print("Scanned:", output.get("scanned", 0))
    print("BUY:", output.get("buy_count", 0))
    print("SELL:", output.get("sell_count", 0))
    print("WAIT:", output.get("wait_count", 0))

    for item in output.get("results", []):
        print(
            item["symbol"],
            item["signal"],
            item["price"],
            "Entry:", item["entry"],
            "SL:", item["stop_loss"],
            "Target:", item["target"]
        )

    print("Errors:", output.get("errors", []))
