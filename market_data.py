
import os
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import urlparse, parse_qs

import pandas as pd
import pyotp
from SmartApi import SmartConnect


IST = ZoneInfo("Asia/Kolkata")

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

    # Extract secret from an Authenticator URI
    if secret.lower().startswith("otpauth://"):
        parsed = urlparse(secret)
        params = parse_qs(parsed.query)
        values = params.get("secret", [])

        if not values:
            raise ValueError(
                "TOTP URI does not contain a secret parameter"
            )

        secret = values[0]

    # Normalize spaces and hyphens
    secret = re.sub(r"[\s-]", "", secret).upper()

    # Remove optional Base32 padding for normalization
    secret = secret.rstrip("=")

    if not secret:
        raise ValueError("TOTP secret is empty after cleaning")

    if not re.fullmatch(r"[A-Z2-7]+", secret):
        raise ValueError(
            "TOTP secret has invalid characters. "
            "Use the original Base32 Secret Key."
        )

    # Validate Base32 decoding without displaying the secret
    try:
        import base64

        padded = secret + "=" * ((8 - len(secret) % 8) % 8)
        base64.b32decode(padded, casefold=True)

    except Exception:
        raise ValueError(
            "TOTP secret is not valid Base32"
        ) from None

    return secret


def create_client():
    api_key = os.getenv("ANGEL_API_KEY")
    client_code = os.getenv("ANGEL_CLIENT_CODE")
    password = os.getenv("ANGEL_PASSWORD")
    raw_secret = os.getenv("ANGEL_TOTP_SECRET")

    if not all([api_key, client_code, password, raw_secret]):
        raise ValueError(
            "Angel One environment variables are missing"
        )

    secret = get_clean_totp_secret(raw_secret)

    client = SmartConnect(api_key=api_key)

    totp = pyotp.TOTP(secret).now()

    session = client.generateSession(
        client_code,
        password,
        totp
    )

    if not isinstance(session, dict) or not session.get("status"):
        message = (
            session.get("message", "Unknown error")
            if isinstance(session, dict)
            else "Invalid login response"
        )

        raise RuntimeError(
            "Angel One login failed: " + str(message)
        )

    return client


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

    end_time = datetime.now(IST)
    start_time = end_time - timedelta(days=days)

    params = {
        "exchange": str(exchange).upper(),
        "symboltoken": str(symbol_token),
        "interval": interval,
        "fromdate": start_time.strftime("%Y-%m-%d %H:%M"),
        "todate": end_time.strftime("%Y-%m-%d %H:%M")
    }

    response = client.getCandleData(params)

    if not isinstance(response, dict) or not response.get("status"):
        message = (
            response.get("message", "Unknown error")
            if isinstance(response, dict)
            else "Invalid API response"
        )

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
        errors="coerce"
    )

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

    return df
