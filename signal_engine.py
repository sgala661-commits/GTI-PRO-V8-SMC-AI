
def generate_signal(df):
    if len(df) < 50:
        return {
            "signal": "WAIT",
            "buy_score": 0,
            "sell_score": 0,
            "reason": "Insufficient candles",
            "volume_ratio": 0
        }

    last = df.iloc[-1]

    required = ["close", "EMA_20", "EMA_50", "RSI_14", "VWAP"]

    if any(col not in df.columns for col in required):
        return {
            "signal": "WAIT",
            "buy_score": 0,
            "sell_score": 0,
            "reason": "Indicators missing",
            "volume_ratio": 0
        }

    close = float(last["close"])
    ema20 = float(last["EMA_20"])
    ema50 = float(last["EMA_50"])
    rsi = float(last["RSI_14"])
    vwap = float(last["VWAP"])

    buy_score = 0
    sell_score = 0
    reasons = []

    # 1. EMA TREND CONFIRMATION
    if close > ema20 > ema50:
        buy_score += 1
        reasons.append("Bullish EMA")

    elif close < ema20 < ema50:
        sell_score += 1
        reasons.append("Bearish EMA")

    # 2. VWAP CONFIRMATION
    if close > vwap:
        buy_score += 1
        reasons.append("Above VWAP")

    elif close < vwap:
        sell_score += 1
        reasons.append("Below VWAP")

    # 3. RSI CONFIRMATION
    if 50 < rsi < 70:
        buy_score += 1
        reasons.append("Bullish RSI")

    elif 30 < rsi < 50:
        sell_score += 1
        reasons.append("Bearish RSI")

    # 4. VOLUME CONFIRMATION
    volume_ratio = 0

    if "volume" in df.columns and len(df) >= 20:
        avg_volume = df["volume"].iloc[-20:].mean()
        current_volume = float(last["volume"])

        if avg_volume > 0:
            volume_ratio = current_volume / avg_volume

            if volume_ratio >= 1.2:
                if close > ema20:
                    buy_score += 1
                    reasons.append("Strong Volume")

                elif close < ema20:
                    sell_score += 1
                    reasons.append("Strong Volume")

    # 5. FINAL SIGNAL
    if buy_score >= 4:
        signal = "STRONG BUY"
        reason = " | ".join(reasons)

    elif sell_score >= 4:
        signal = "STRONG SELL"
        reason = " | ".join(reasons)

    elif buy_score >= 3:
        signal = "BUY"
        reason = " | ".join(reasons)

    elif sell_score >= 3:
        signal = "SELL"
        reason = " | ".join(reasons)

    else:
        signal = "WAIT"
        reason = "Signal confirmation pending"

    return {
        "signal": signal,
        "buy_score": buy_score,
        "sell_score": sell_score,
        "reason": reason,
        "volume_ratio": round(volume_ratio, 2)
    }
