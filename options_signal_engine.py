
def generate_options_signal(
    spot_price,
    spot_ema20,
    spot_ema50,
    ce_quote,
    pe_quote,
    pcr
):
    """
    Analyze live spot trend and CE/PE market data.
    Returns CALL_BUY, PUT_BUY or WAIT.
    No automatic orders are placed.
    """

    result = {
        "signal": "WAIT",
        "confidence": 0,
        "reason": [],
        "warnings": []
    }

    # Validate spot data
    try:
        spot_price = float(spot_price)
        spot_ema20 = float(spot_ema20)
        spot_ema50 = float(spot_ema50)
        pcr = float(pcr)
    except (TypeError, ValueError):
        result["warnings"].append("Invalid spot or PCR data")
        return result

    if min(spot_price, spot_ema20, spot_ema50, pcr) <= 0:
        result["warnings"].append("Spot, EMA and PCR must be positive")
        return result

    # Validate option quotes
    required = ["ltp", "oi", "volume", "buy_quantity", "sell_quantity"]

    for name, quote in [("CE", ce_quote), ("PE", pe_quote)]:
        if not isinstance(quote, dict):
            result["warnings"].append(name + " quote missing")
            return result

        for field in required:
            if field not in quote or quote[field] is None:
                result["warnings"].append(
                    name + " missing field: " + field
                )
                return result

        try:
            for field in required:
                quote[field] = float(quote[field])
        except (TypeError, ValueError):
            result["warnings"].append(name + " has invalid quote data")
            return result

        if quote["ltp"] <= 0 or quote["oi"] <= 0:
            result["warnings"].append(name + " LTP/OI unavailable")
            return result

        if quote["volume"] <= 0:
            result["warnings"].append(name + " volume unavailable")
            return result

    ce_score = 0
    pe_score = 0

    # Spot trend
    if spot_price > spot_ema20 > spot_ema50:
        ce_score += 2
        result["reason"].append("Bullish spot EMA trend")

    elif spot_price < spot_ema20 < spot_ema50:
        pe_score += 2
        result["reason"].append("Bearish spot EMA trend")

    # PCR context only
    if pcr >= 1.3:
        ce_score += 1
        result["reason"].append("Bullish PCR context")

    elif pcr <= 0.7:
        pe_score += 1
        result["reason"].append("Bearish PCR context")

    # Option demand imbalance
    ce_demand = ce_quote["buy_quantity"] > ce_quote["sell_quantity"]
    pe_demand = pe_quote["buy_quantity"] > pe_quote["sell_quantity"]

    if ce_demand:
        ce_score += 1
        result["reason"].append("CE buy quantity is higher")

    if pe_demand:
        pe_score += 1
        result["reason"].append("PE buy quantity is higher")

    # Minimum volume and OI checks already passed.
    # Require a clear score difference.
    difference = ce_score - pe_score

    if ce_score >= 3 and difference >= 2:
        result["signal"] = "CALL_BUY"
        result["confidence"] = min(90, 60 + ce_score * 10)

    elif pe_score >= 3 and difference <= -2:
        result["signal"] = "PUT_BUY"
        result["confidence"] = min(90, 60 + pe_score * 10)

    else:
        result["reason"].append("No clear directional confirmation")

    result["ce_score"] = ce_score
    result["pe_score"] = pe_score

    return result
