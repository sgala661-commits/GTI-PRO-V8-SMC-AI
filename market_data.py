
import os
import re
import base64
import time
import threading
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import urlparse, parse_qs

import pandas as pd
import pyotp
from SmartApi import SmartConnect


IST = ZoneInfo("Asia/Kolkata")

ANGEL_TIMEOUT = 25
ANGEL_API_ROOT = "https://apiconnect-v2.angelone.in"

# Conservative API protection settings
API_MIN_INTERVAL = 1.1
RATE_LIMIT_COOLDOWN = 65
CANDLE_CACHE_SECONDS = 60
SESSION_SECONDS = 1800

_client = None
_client_created = 0.0

_api_lock = threading.RLock()
_last_request = 0.0
_cooldown_until = 0.0

_candle_cache = {}

VALID_INTERVALS = {
    "ONE_MINUTE",
    "THREE_MINUTE",
    "FIVE_MINUTE",
    "TEN_MINUTE",
    "FIFTEEN_MINUTE",
    "THIRTY_MINUTE",
    "ONE_HOUR",
    "ONE_DAY"
}


def get_clean_totp_secret(raw_secret):

    if not raw_secret:
        raise ValueError("ANGEL_TOTP_SECRET is empty")

    secret = raw_secret.strip()

    if secret.lower().startswith("otpauth://"):
        parsed = urlparse(secret)
        params = parse_qs(parsed.query)
        values = params.get("secret", [])

        if not values:
            raise ValueError("TOTP URI does not contain secret")

        secret = values[0]

    secret = re.sub(r"[\s-]", "", secret).upper()
    secret = secret.rstrip("=")

    if not secret:
        raise ValueError("TOTP secret is empty")

    if not re.fullmatch(r"[A-Z2-7]+", secret):
        raise ValueError("Invalid Base32 TOTP secret")

    try:
        padded = secret + "=" * ((8 - len(secret) % 8) % 8)
        base64.b32decode(padded, casefold=True)

    except Exception:
        raise ValueError("Invalid Base32 TOTP secret") from None

    return secret


def _wait_for_api():

    global _last_request

    now = time.monotonic()

    if now < _cooldown_until:
        remaining = int(_cooldown_until - now) + 1

        raise RuntimeError(
            f"Angel One rate limit cooldown. "
            f"Try again after {remaining} seconds."
        )

    delay = API_MIN_INTERVAL - (now - _last_request)

    if delay > 0:
        time.sleep(delay)

    _last_request = time.monotonic()


def _check_rate_limit(message):

    global _cooldown_until

    message = str(message).lower()

    if any(term in message for term in (
        "exceeding access rate",
        "rate limit",
        "too many requests",
        "429"
    )):
        _cooldown_until = (
            time.monotonic() + RATE_LIMIT_COOLDOWN
        )

        raise RuntimeError(
            "Angel One rate limit exceeded. "
            "Please wait at least 65 seconds."
        )


def create_client():

    global _client, _client_created

    with _api_lock:

        now = time.monotonic()

        # Reuse existing login session
        if (
            _client is not None
            and now - _client_created < SESSION_SECONDS
        ):
            return _client

        api_key = os.getenv("ANGEL_API_KEY")
        client_code = os.getenv("ANGEL_CLIENT_CODE")
        password = os.getenv("ANGEL_PASSWORD")
        raw_secret = os.getenv("ANGEL_TOTP_SECRET")

        if not all([
            api_key,
            client_code,
            password,
            raw_secret
        ]):
            raise ValueError(
                "Angel One environment variables are missing"
            )

        secret = get_clean_totp_secret(raw_secret)

        _wait_for_api()

        client = SmartConnect(
            api_key=api_key,
            root=ANGEL_API_ROOT,
            timeout=ANGEL_TIMEOUT
        )

        totp = pyotp.TOTP(secret).now()

        try:
            session = client.generateSession(
                client_code,
                password,
                totp
            )

        except Exception as exc:
            _check_rate_limit(str(exc))

            raise RuntimeError(
                "Angel One login connection failed. "
                f"Error type: {type(exc).__name__}"
            ) from None

        if not isinstance(session, dict):
            raise RuntimeError("Invalid Angel One login response")

        if not session.get("status"):

            message = session.get("message", "Unknown error")
            _check_rate_limit(message)

            raise RuntimeError(
                "Angel One login failed: " + str(message)
            )

        _client = client
        _client_created = time.monotonic()

        return _client


def get_historical_candles(
    client,
    symbol_token,
    interval="FIVE_MINUTE",
    days=5,
    exchange="NSE"
):

    if not symbol_token:
        raise ValueError("Symbol token is required")

    if interval not in VALID_INTERVALS:
        raise ValueError("Invalid candle interval")

    if not isinstance(days, int) or days < 1 or days > 365:
        raise ValueError("Days must be between 1 and 365")

    if not exchange:
        raise ValueError("Exchange is required")

    cache_key = (
        str(exchange).upper(),
        str(symbol_token),
        interval,
        days
    )

    with _api_lock:

        cached = _candle_cache.get(cache_key)

        if cached is not None:
            cached_time, cached_df = cached

            if time.monotonic() - cached_time < CANDLE_CACHE_SECONDS:
                return cached_df.copy()

        _wait_for_api()

        end_time = datetime.now(IST)
        start_time = end_time - timedelta(days=days)

        params = {
            "exchange": str(exchange).upper(),
            "symboltoken": str(symbol_token),
            "interval": interval,
            "fromdate": start_time.strftime("%Y-%m-%d %H:%M"),
            "todate": end_time.strftime("%Y-%m-%d %H:%M")
        }

        try:
            response = client.getCandleData(params)

        except Exception as exc:
            _check_rate_limit(str(exc))

            raise RuntimeError(
                "Candle API connection failed. "
                f"Error type: {type(exc).__name__}"
            ) from None

        if not isinstance(response, dict):
            raise RuntimeError("Invalid candle API response")

        if not response.get("status"):

            message = response.get("message", "Unknown error")

            _check_rate_limit(message)

            raise RuntimeError(
                "Candle API failed: " + str(message)
            )

        rows = response.get("data") or []

        if not rows:
            raise ValueError("No candle data received")

        columns = [
            "time",
            "open",
            "high",
            "low",
            "close",
            "volume"
        ]

        df = pd.DataFrame(rows, columns=columns)

        df["time"] = pd.to_datetime(
            df["time"],
            errors="coerce",
            utc=True
        ).dt.tz_convert("Asia/Kolkata")

        numeric_columns = [
            "open",
            "high",
            "low",
            "close",
            "volume"
        ]

        for col in numeric_columns:
            df[col] = pd.to_numeric(
                df[col],
                errors="coerce"
            )

        df = df.dropna(subset=columns)

        df = df[
            (df["open"] > 0) &
            (df["high"] > 0) &
            (df["low"] > 0) &
            (df["close"] > 0) &
            (df["volume"] >= 0) &
            (df["high"] >= df["low"]) &
            (df["high"] >= df["open"]) &
            (df["high"] >= df["close"]) &
            (df["low"] <= df["open"]) &
            (df["low"] <= df["close"])
        ]

        df = (
            df
            .drop_duplicates(subset=["time"], keep="last")
            .sort_values("time")
            .reset_index(drop=True)
        )

        if df.empty:
            raise ValueError("No valid candles available")

        # Limit cache growth
        if len(_candle_cache) >= 300:
            _candle_cache.clear()

        _candle_cache[cache_key] = (
            time.monotonic(),
            df.copy()
        )

        return df.copy()
