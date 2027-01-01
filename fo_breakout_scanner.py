
import re
import pandas as pd

from universe import download_master, get_cash_universe
from market_data import create_client, get_historical_candles


# GTI PRO V8 - F&O Early Breakout / Breakdown Scanner
BATCH_SIZE = 15
CANDLE_DAYS = 5
VOLUME_MULTIPLIER = 1.30
EARLY_ZONE_PERCENT = 0.35


def normalise_name(value):
    value = str(value or "").upper().strip()
    return re.sub(r"[^A-Z0-9]", "", value)


def get_underlying_symbol(row):
    """
    Extract stock code from Angel One futures symbol.
    Example: 360ONE27JAN27FUT -> 360ONE
    Company full name is only used as fallback.
    """
    symbol = str(row.get("symbol", "")).upper().strip()

    match = re.match(
        r"^(.+?)(\d{1,2}[A-Z]{3}(?:\d{2,4})?)FUT$",
        symbol
    )

    if match:
        return match.group(1)

    name = row.get("name")

    if name and str(name).strip().lower() not in ("nan", "none"):
        return str(name).strip().upper()

    return ""


def build_fo_stock_universe(master):

    cash = get_cash_universe(master).copy()

    cash["base_symbol"] = (
        cash["symbol"].astype(str)
        .str.upper()
        .str.replace("-EQ", "", regex=False)
    )

    cash_map = {
        normalise_name(row["base_symbol"]): {
            "symbol": row["symbol"],
            "token": str(row["token"])
        }
        for _, row in cash.iterrows()
    }

    exchange = (
        master["exch_seg"].astype(str).str.upper().str.strip()
    )

    instrument = (
        master["instrumenttype"].astype(str).str.upper().str.strip()
    )

    futures = master[
        exchange.isin(["NFO", "NFO_FO", "NFOFO"]) &
        instrument.eq("FUTSTK")
    ].copy()

    stocks = {}

    for _, row in futures.iterrows():

        underlying = get_underlying_symbol(row)
        key = normalise_name(underlying)

        if not key or key not in cash_map:
            continue

        item = cash_map[key]

        stocks[item["symbol"]] = {
            "symbol": item["symbol"],
            "token": item["token"],
            "underlying": item["symbol"].replace("-EQ", "")
        }

    return sorted(
        stocks.values(),
        key=lambda item: item["symbol"]
    )


def prepare_timeframe(df, timeframe):

    data = df.copy()

    if timeframe == "15M":

        data = (
            data.set_index("time")
            .resample("15min")
            .agg({
                "open": "first",
                "high": "max",
                "low": "min",
                "close": "last",
                "volume": "sum"
            })
            .dropna()
            .reset_index()
        )

    return data


def analyse_candles(df, symbol, timeframe):

    if df is None or len(df) < 25:

        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "signal": "WAIT",
            "reason": "Not enough candle data"
        }

    data = prepare_timeframe(df, timeframe)

    if len(data) < 22:

        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "signal": "WAIT",
            "reason": "Not enough timeframe candles"
        }

    data["ema20"] = data["close"].ewm(
        span=20, adjust=False
    ).mean()

    data["ema50"] = data["close"].ewm(
        span=50, adjust=False
    ).mean()

    data["avg_volume"] = (
        data["volume"].shift(1).rolling(20).mean()
    )

    data["resistance"] = (
        data["high"].shift(1).rolling(20).max()
    )

    data["support"] = (
        data["low"].shift(1).rolling(20).min()
    )

    current = data.iloc[-1]

    required = [
        current["close"],
        current["resistance"],
        current["support"],
        current["ema20"],
        current["ema50"]
    ]

    if any(pd.isna(value) for value in required):

        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "signal": "WAIT",
            "reason": "Indicator data unavailable"
        }

    price = float(current["close"])
    resistance = float(current["resistance"])
    support = float(current["support"])
    ema20 = float(current["ema20"])
    ema50 = float(current["ema50"])

    avg_value = current["avg_volume"]
    volume_value = current["volume"]

    avg_volume = (
        float(avg_value) if pd.notna(avg_value) else 0.0
    )

    volume = (
        float(volume_value) if pd.notna(volume_value) else 0.0
    )

    volume_ratio = (
        volume / avg_volume if avg_volume > 0 else 0
    )

    if price <= 0 or resistance <= 0 or support <= 0:

        return {
            "symbol": symbol,
            "timeframe": timeframe,
            "signal": "WAIT",
            "reason": "Invalid price or levels"
        }

    distance_resistance = (
        (resistance - price) / resistance
    ) * 100

    distance_support = (
        (price - support) / support
    ) * 100

    bullish_trend = ema20 > ema50
    bearish_trend = ema20 < ema50

    signal = "WAIT"
    confidence = 0
    reasons = []

    # Confirmed breakout
    if (
        price > resistance
        and volume_ratio >= VOLUME_MULTIPLIER
        and bullish_trend
    ):

        signal = "CONFIRMED_BREAKOUT"
        confidence = 85

        reasons.extend([
            "Price crossed previous resistance",
            "Volume expansion confirmed",
            "EMA20 above EMA50"
        ])

    # Confirmed breakdown
    elif (
        price < support
        and volume_ratio >= VOLUME_MULTIPLIER
        and bearish_trend
    ):

        signal = "CONFIRMED_BREAKDOWN"
        confidence = 85

        reasons.extend([
            "Price crossed previous support",
            "Volume expansion confirmed",
            "EMA20 below EMA50"
        ])

    # Early breakout
    elif (
        0 <= distance_resistance <= EARLY_ZONE_PERCENT
        and volume_ratio >= 1.0
        and bullish_trend
    ):

        signal = "EARLY_BREAKOUT"
        confidence = 70

        reasons.extend([
            "Price is near previous resistance",
            "Volume is above average",
            "Bullish EMA trend"
        ])

    # Early breakdown
    elif (
        0 <= distance_support <= EARLY_ZONE_PERCENT
        and volume_ratio >= 1.0
        and bearish_trend
    ):

        signal = "EARLY_BREAKDOWN"
        confidence = 70

        reasons.extend([
            "Price is near previous support",
            "Volume is above average",
            "Bearish EMA trend"
        ])

    else:

        reasons.append(
            "No qualifying breakout or breakdown setup"
        )

    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "signal": signal,
        "confidence": confidence,
        "price": round(price, 2),
        "resistance": round(resistance, 2),
        "support": round(support, 2),
        "ema20": round(ema20, 2),
        "ema50": round(ema50, 2),
        "volume": int(volume),
        "average_volume": round(avg_volume, 2),
        "volume_ratio": round(volume_ratio, 2),
        "distance_to_resistance_percent": round(
            distance_resistance, 3
        ),
        "distance_to_support_percent": round(
            distance_support, 3
        ),
        "reason": "; ".join(reasons)
    }


def run_fo_breakout_scan(batch=0, batch_size=BATCH_SIZE):

    batch = max(0, int(batch))
    batch_size = max(1, min(int(batch_size), BATCH_SIZE))

    master = download_master()
    stocks = build_fo_stock_universe(master)

    total = len(stocks)

    start = batch * batch_size
    end = start + batch_size

    selected = stocks[start:end]

    if not selected:

        return {
            "status": "success",
            "scanner": "GTI PRO V8 F&O EARLY SCANNER",
            "message": "No stocks in this batch",
            "total_stocks": total,
            "batch": batch,
            "batch_size": batch_size,
            "results": [],
            "signals": [],
            "errors": []
        }

    client = create_client()

    results = []
    errors = []

    for stock in selected:

        symbol = stock["symbol"]
        token = stock["token"]

        try:

            candles = get_historical_candles(
                client=client,
                symbol_token=token,
                interval="FIVE_MINUTE",
                days=CANDLE_DAYS,
                exchange="NSE"
            )

            five_minute = analyse_candles(
                candles, symbol, "5M"
            )

            fifteen_minute = analyse_candles(
                candles, symbol, "15M"
            )

            results.append(five_minute)
            results.append(fifteen_minute)

        except Exception as exc:

            errors.append({
                "symbol": symbol,
                "error": str(exc)
            })

    signals = [
        item for item in results
        if item.get("signal") != "WAIT"
    ]

    return {
        "status": "success",
        "scanner": "GTI PRO V8 F&O EARLY SCANNER",
        "automatic_orders": False,
        "coverage": "NSE stock F&O underlyings",
        "index_futures_included": False,
        "total_stocks": total,
        "batch": batch,
        "batch_size": batch_size,
        "scanned_stocks": len(selected),
        "next_batch": batch + 1 if end < total else None,
        "signal_count": len(signals),
        "results": results,
        "signals": signals,
        "errors": errors
    }


if __name__ == "__main__":

    import json

    output = run_fo_breakout_scan(batch=0)

    print(json.dumps(
        output,
        indent=2,
        default=str
    ))
