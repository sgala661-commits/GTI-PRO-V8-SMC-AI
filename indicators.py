import pandas as pd


def calculate_indicators(df):
    data = df.copy()

    required = ["high", "low", "close", "volume"]
    if not all(col in data.columns for col in required):
        raise ValueError("Missing required columns")

    data["EMA_20"] = data["close"].ewm(span=20, adjust=False).mean()
    data["EMA_50"] = data["close"].ewm(span=50, adjust=False).mean()

    delta = data["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(alpha=1/14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/14, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, float("nan"))
    data["RSI_14"] = 100 - (100 / (1 + rs))

    typical_price = (data["high"] + data["low"] + data["close"]) / 3
    volume_sum = data["volume"].cumsum()

    data["VWAP"] = (
        (typical_price * data["volume"]).cumsum()
        / volume_sum.replace(0, float("nan"))
    )

    return data
