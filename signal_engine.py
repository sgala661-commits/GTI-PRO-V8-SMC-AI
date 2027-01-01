
def generate_signal(df):
    if len(df) < 50:
        return {
            "signal": "WAIT",
            "buy_score": 0,
            "sell_score": 0,
            "reason": "Insufficient candles"
        }

    last = df.iloc[-1]

    required = ["close", "EMA_20", "EMA_50", "RSI_14", "VWAP"]

    if any(col not in df.columns for col in required):
        return {
            "signal": "WAIT",
            "buy_score": 0,
            "sell_score": 0,
            "reason": "Indicators missing"
        }

    buy_score = 0
    sell_score = 0

    if last["close"] > last["EMA_20"] > last["EMA_50"]:
        buy_score += 1

    if last["close"] < last["EMA_20"] < last["EMA_50"]:
        sell_score += 1

    if last["close"] > last["VWAP"]:
        buy_score += 1
    elif last["close"] < last["VWAP"]:
        sell_score += 1

    if 50 < last["RSI_14"] < 70:
        buy_score += 1
    elif 30 < last["RSI_14"] < 50:
        sell_score += 1

    if buy_score >= 3:
        signal = "BUY"
        reason = "Bullish EMA, VWAP and RSI confirmation"

    elif sell_score >= 3:
        signal = "SELL"
        reason = "Bearish EMA, VWAP and RSI confirmation"

    else:
        signal = "WAIT"
        reason = "Signal confirmation pending"

    return {
        "signal": signal,
        "buy_score": buy_score,
        "sell_score": sell_score,
        "reason": reason
    }
