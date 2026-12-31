
import pandas as pd


# ==========================================
# CONFIGURATION
# ==========================================

SWING_LEFT = 3
SWING_RIGHT = 3
FVG_MIN_GAP_PERCENT = 0.05
EQUAL_LEVEL_TOLERANCE = 0.15


# ==========================================
# SWING HIGH / LOW DETECTION
# ==========================================

def detect_swing_points(df, left=SWING_LEFT, right=SWING_RIGHT):

    swing_highs = []
    swing_lows = []

    for i in range(left, len(df) - right):

        candle_high = float(df.iloc[i]["high"])
        candle_low = float(df.iloc[i]["low"])

        left_window = df.iloc[i-left:i]
        right_window = df.iloc[i+1:i+right+1]

        if (
            candle_high > float(left_window["high"].max())
            and candle_high >= float(right_window["high"].max())
        ):
            swing_highs.append({
                "index": i,
                "price": candle_high
            })

        if (
            candle_low < float(left_window["low"].min())
            and candle_low <= float(right_window["low"].min())
        ):
            swing_lows.append({
                "index": i,
                "price": candle_low
            })

    return swing_highs, swing_lows


# ==========================================
# BOS / CHOCH DETECTION
# ==========================================

def detect_bos_choch(df, lookback=20):

    if len(df) < 10:
        return []

    swing_highs, swing_lows = detect_swing_points(df)

    events = []
    trend = "NEUTRAL"

    last_broken_high = -1
    last_broken_low = -1

    for i in range(len(df)):

        candle = df.iloc[i]
        close = float(candle["close"])

        available_highs = [
            item for item in swing_highs
            if item["index"] < i
        ]

        available_lows = [
            item for item in swing_lows
            if item["index"] < i
        ]

        if available_highs:

            level = available_highs[-1]

            if (
                close > level["price"]
                and level["index"] != last_broken_high
            ):

                event_type = (
                    "BULLISH_CHOCH"
                    if trend == "BEARISH"
                    else "BULLISH_BOS"
                )

                events.append({
                    "index": i,
                    "type": event_type,
                    "price": close,
                    "level": level["price"]
                })

                trend = "BULLISH"
                last_broken_high = level["index"]

        if available_lows:

            level = available_lows[-1]

            if (
                close < level["price"]
                and level["index"] != last_broken_low
            ):

                event_type = (
                    "BEARISH_CHOCH"
                    if trend == "BULLISH"
                    else "BEARISH_BOS"
                )

                events.append({
                    "index": i,
                    "type": event_type,
                    "price": close,
                    "level": level["price"]
                })

                trend = "BEARISH"
                last_broken_low = level["index"]

    return events


# ==========================================
# FAIR VALUE GAP DETECTION
# ==========================================

def detect_fvg(df):

    gaps = []

    for i in range(2, len(df)):

        first = df.iloc[i - 2]
        middle = df.iloc[i - 1]
        third = df.iloc[i]

        middle_range = (
            float(middle["high"]) -
            float(middle["low"])
        )

        if middle_range <= 0:
            continue

        # BULLISH FVG

        if float(third["low"]) > float(first["high"]):

            gap_low = float(first["high"])
            gap_high = float(third["low"])

            gap_percent = (
                (gap_high - gap_low)
                / max(abs(gap_low), 0.000001)
            ) * 100

            if gap_percent < FVG_MIN_GAP_PERCENT:
                continue

            mitigated = False
            mitigation_index = None

            for j in range(i + 1, len(df)):

                if float(df.iloc[j]["low"]) <= gap_low:
                    mitigated = True
                    mitigation_index = j
                    break

            gaps.append({
                "index": i,
                "type": "BULLISH_FVG",
                "low": gap_low,
                "high": gap_high,
                "mitigated": mitigated,
                "mitigation_index": mitigation_index
            })

        # BEARISH FVG

        elif float(third["high"]) < float(first["low"]):

            gap_low = float(third["high"])
            gap_high = float(first["low"])

            gap_percent = (
                (gap_high - gap_low)
                / max(abs(gap_high), 0.000001)
            ) * 100

            if gap_percent < FVG_MIN_GAP_PERCENT:
                continue

            mitigated = False
            mitigation_index = None

            for j in range(i + 1, len(df)):

                if float(df.iloc[j]["high"]) >= gap_high:
                    mitigated = True
                    mitigation_index = j
                    break

            gaps.append({
                "index": i,
                "type": "BEARISH_FVG",
                "low": gap_low,
                "high": gap_high,
                "mitigated": mitigated,
                "mitigation_index": mitigation_index
            })

    return gaps


# ==========================================
# ORDER BLOCK DETECTION
# ==========================================

def detect_order_blocks(df, lookback=10):

    blocks = []

    structure = detect_bos_choch(df)

    for event in structure:

        event_index = event["index"]
        event_type = event["type"]

        start = max(0, event_index - lookback)

        # Find last opposite candle before structure break

        for i in range(event_index - 1, start - 1, -1):

            candle = df.iloc[i]

            open_price = float(candle["open"])
            close_price = float(candle["close"])

            if event_type.startswith("BULLISH"):

                if close_price < open_price:

                    block_type = "BULLISH_ORDER_BLOCK"

                else:
                    continue

            elif event_type.startswith("BEARISH"):

                if close_price > open_price:

                    block_type = "BEARISH_ORDER_BLOCK"

                else:
                    continue

            else:
                continue

            zone_low = float(candle["low"])
            zone_high = float(candle["high"])

            mitigated = False
            mitigation_index = None

            for j in range(event_index + 1, len(df)):

                future = df.iloc[j]

                if (
                    float(future["low"]) <= zone_high
                    and float(future["high"]) >= zone_low
                ):
                    mitigated = True
                    mitigation_index = j
                    break

            blocks.append({
                "index": i,
                "type": block_type,
                "low": zone_low,
                "high": zone_high,
                "break_index": event_index,
                "mitigated": mitigated,
                "mitigation_index": mitigation_index
            })

            break

    return blocks


# ==========================================
# LIQUIDITY SWEEP DETECTION
# ==========================================

def detect_liquidity_sweeps(df, lookback=20):

    sweeps = []

    swing_highs, swing_lows = detect_swing_points(df)

    for i in range(len(df)):

        candle = df.iloc[i]

        available_highs = [
            item for item in swing_highs
            if item["index"] < i
        ]

        available_lows = [
            item for item in swing_lows
            if item["index"] < i
        ]

        if available_highs:

            level = available_highs[-1]["price"]

            if (
                float(candle["high"]) > level
                and float(candle["close"]) < level
            ):

                sweeps.append({
                    "index": i,
                    "type": "BUY_SIDE_LIQUIDITY_SWEEP",
                    "level": float(level)
                })

        if available_lows:

            level = available_lows[-1]["price"]

            if (
                float(candle["low"]) < level
                and float(candle["close"]) > level
            ):

                sweeps.append({
                    "index": i,
                    "type": "SELL_SIDE_LIQUIDITY_SWEEP",
                    "level": float(level)
                })

    return sweeps


# ==========================================
# EQUAL HIGH / EQUAL LOW DETECTION
# ==========================================

def detect_equal_levels(df, tolerance=EQUAL_LEVEL_TOLERANCE):

    equal_levels = []

    swing_highs, swing_lows = detect_swing_points(df)

    def find_equal(points, level_type):

        for i in range(1, len(points)):

            previous = points[i - 1]
            current = points[i]

            average = (
                previous["price"] + current["price"]
            ) / 2

            if average == 0:
                continue

            difference = (
                abs(previous["price"] - current["price"])
                / abs(average)
            ) * 100

            if difference <= tolerance:

                equal_levels.append({
                    "index": current["index"],
                    "type": level_type,
                    "price": round(average, 4),
                    "first_index": previous["index"]
                })

    find_equal(swing_highs, "EQUAL_HIGH")
    find_equal(swing_lows, "EQUAL_LOW")

    return equal_levels


# ==========================================
# BUILD ALL CHART OVERLAYS
# ==========================================

def build_chart_overlays(df):

    required = [
        "open",
        "high",
        "low",
        "close"
    ]

    if not all(col in df.columns for col in required):
        raise ValueError("Missing OHLC columns")

    if df.empty:
        raise ValueError("Empty market data")

    data = df.copy()

    for col in required:
        data[col] = pd.to_numeric(
            data[col],
            errors="coerce"
        )

    data = data.dropna(subset=required).reset_index(drop=True)

    return {
        "structure": detect_bos_choch(data),
        "order_blocks": detect_order_blocks(data),
        "fair_value_gaps": detect_fvg(data),
        "liquidity_sweeps": detect_liquidity_sweeps(data),
        "equal_levels": detect_equal_levels(data)
    }
