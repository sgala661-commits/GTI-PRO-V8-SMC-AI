
import threading
import time

import pandas as pd
from flask import Blueprint, jsonify, request

from market_data import create_client, get_historical_candles
from indicators import calculate_indicators
from chart_overlays import build_chart_overlays
from signal_engine import generate_signal


chart_api = Blueprint("chart_api", __name__)

DEFAULT_SYMBOL = "360ONE-EQ"
DEFAULT_TOKEN = "13061"

_client = None
_client_lock = threading.Lock()

_cache = {}
_cache_lock = threading.Lock()
CACHE_SECONDS = 60


TIMEFRAME_MAP = {
    "5M": "FIVE_MINUTE",
    "FIVE_MINUTE": "FIVE_MINUTE",
    "15M": "FIFTEEN_MINUTE",
    "FIFTEEN_MINUTE": "FIFTEEN_MINUTE"
}


def get_angel_client():
    global _client

    with _client_lock:
        if _client is None:
            _client = create_client()

        return _client


def get_chart_candles(symbol_token, timeframe, days):
    cache_key = (symbol_token, timeframe, days)
    current_time = time.monotonic()

    with _cache_lock:
        cached = _cache.get(cache_key)

        if cached:
            cached_time, cached_df = cached

            if current_time - cached_time < CACHE_SECONDS:
                return cached_df.copy()

    client = get_angel_client()

    df = get_historical_candles(
        client=client,
        symbol_token=symbol_token,
        interval=timeframe,
        days=days,
        exchange="NSE"
    )

    if df is None or df.empty:
        raise ValueError("Angel One returned no candle data")

    with _cache_lock:
        _cache[cache_key] = (current_time, df.copy())

    return df


def convert_chart_time(value):
    timestamp = pd.Timestamp(value)

    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize("Asia/Kolkata")

    return int(timestamp.timestamp())


@chart_api.route("/api/chart")
def chart_data():

    symbol = request.args.get(
        "symbol",
        DEFAULT_SYMBOL
    ).upper()

    symbol_token = request.args.get(
        "symbol_token",
        DEFAULT_TOKEN
    )

    requested_timeframe = request.args.get(
        "timeframe",
        "FIVE_MINUTE"
    ).upper()

    timeframe = TIMEFRAME_MAP.get(requested_timeframe)

    if not timeframe:
        return jsonify({
            "status": "error",
            "message": "Use 5M or 15M timeframe"
        }), 400

    if not symbol_token.isdigit():
        return jsonify({
            "status": "error",
            "message": "Invalid symbol token"
        }), 400

    try:
        days = int(request.args.get("days", "5"))

        if days < 1 or days > 30:
            raise ValueError("Days must be between 1 and 30")

        df = get_chart_candles(
            symbol_token=symbol_token,
            timeframe=timeframe,
            days=days
        )

        df = calculate_indicators(df)

        overlays = build_chart_overlays(df)

        signal = generate_signal(df)

        candles = df.copy()

        candles["time"] = candles["time"].apply(
            convert_chart_time
        )

        candle_data = candles[
            ["time", "open", "high", "low", "close"]
        ].to_dict(orient="records")

        ema_data = candles[
            ["time", "EMA_20", "EMA_50"]
        ].astype(object)

        ema_data = ema_data.where(
            pd.notna(ema_data),
            None
        )

        ema_records = ema_data.to_dict(
            orient="records"
        )

        volume_data = candles[
            ["time", "volume"]
        ].to_dict(orient="records")

        return jsonify({
            "status": "success",
            "source": "ANGEL_ONE",
            "symbol": symbol,
            "symbol_token": symbol_token,
            "timeframe": timeframe,
            "candles": candle_data,
            "ema": ema_records,
            "volume": volume_data,
            "overlays": overlays,
            "signal": signal
        })

    except Exception as error:
        return jsonify({
            "status": "error",
            "source": "ANGEL_ONE",
            "symbol": symbol,
            "message": str(error)
        }), 503
