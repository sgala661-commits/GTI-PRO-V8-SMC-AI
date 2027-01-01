from datetime import datetime
from zoneinfo import ZoneInfo
import re

import pandas as pd

from universe import get_universe
from market_data import create_client, get_historical_candles
from live_options import get_spot_price
from options_signal_engine import generate_options_signal
from options_greeks import calculate_option_greeks
from options_selling_engine import generate_selling_strategies
from fo_breakout_scanner import run_fo_breakout_scan


IST = ZoneInfo("Asia/Kolkata")
CANDLE_INTERVAL = "FIVE_MINUTE"
CANDLE_DAYS = 5
BATCH_SIZE = 50


def get_spot_token(cash_universe, symbol):
    symbol = str(symbol).upper().strip()

    if not symbol.endswith("-EQ"):
        symbol += "-EQ"

    rows = cash_universe[
        cash_universe["symbol"]
        .astype(str).str.upper() == symbol
    ]

    if rows.empty:
        raise ValueError("Spot symbol not found: " + symbol)

    return str(rows.iloc[0]["token"])


def get_expiry_chain(options, underlying):
    data = options.copy()
    underlying = str(underlying).upper().strip()

    if underlying.endswith("-EQ"):
        underlying = underlying[:-3]

    data["symbol"] = data["symbol"].astype(str).str.upper()
    data["option_type"] = (
        data["option_type"].astype(str).str.upper()
    )

    # Match the complete underlying, not just its prefix.
    pattern = (
        r"^" + re.escape(underlying)
        + r"\d{1,2}[A-Z]{3}\d{2,4}"
    )

    data = data[
        data["symbol"].str.match(pattern, na=False)
        & data["option_type"].isin(["CE", "PE"])
    ].copy()

    data["expiry_date"] = pd.to_datetime(
        data["expiry"],
        format="%d%b%Y",
        errors="coerce"
    )

    data = data.dropna(subset=["expiry_date"])
    today = datetime.now(IST).date()

    data = data[
        data["expiry_date"].dt.date >= today
    ]

    if data.empty:
        raise ValueError(
            "No upcoming options expiry for " + underlying
        )

    expiry = data["expiry_date"].min()
    chain = data[data["expiry_date"] == expiry].copy()

    return chain, expiry


def get_contract_lot_size(chain):
    columns = [
        "lotsize", "lot_size", "lotSize",
        "market_lot", "marketLot"
    ]

    for column in columns:
        if column not in chain.columns:
            continue

        values = pd.to_numeric(
            chain[column], errors="coerce"
        ).dropna()

        values = values[values > 0].unique()

        if len(values) == 1:
            return int(values[0]), True

    return 1, False


def get_full_quotes_batch(client, contracts):
    quotes = {}

    tokens = (
        contracts["token"]
        .astype(str)
        .drop_duplicates()
        .tolist()
    )

    for start in range(0, len(tokens), BATCH_SIZE):
        batch = tokens[start:start + BATCH_SIZE]

        response = client.getMarketData(
            "FULL", {"NFO": batch}
        )

        if (
            not isinstance(response, dict)
            or not response.get("status")
        ):
            message = (
                response.get("message", "Unknown error")
                if isinstance(response, dict)
                else "Invalid response"
            )
            raise RuntimeError("Option quote error: " + str(message))

        data = response.get("data") or {}

        for item in data.get("fetched") or []:
            token = str(item.get("symbolToken", ""))

            if not token:
                continue

            quotes[token] = {
                "symbol": item.get("tradingSymbol", ""),
                "token": token,
                "ltp": float(item.get("ltp") or 0),
                "oi": float(item.get("opnInterest") or 0),
                "volume": float(item.get("tradeVolume") or 0),
                "buy_quantity": float(item.get("totBuyQuan") or 0),
                "sell_quantity": float(item.get("totSellQuan") or 0)
            }

        if data.get("unfetched"):
            raise RuntimeError(
                "Incomplete option quotes for this batch"
            )

    missing = [token for token in tokens if token not in quotes]

    if missing:
        raise RuntimeError(
            "Missing option quotes: " + str(missing[:5])
        )

    return quotes


def calculate_full_expiry_pcr(chain, quotes):
    ce_oi = 0.0
    pe_oi = 0.0

    for _, contract in chain.iterrows():
        quote = quotes[str(contract["token"])]

        if contract["option_type"] == "CE":
            ce_oi += quote["oi"]
        elif contract["option_type"] == "PE":
            pe_oi += quote["oi"]

    if ce_oi <= 0:
        raise ValueError("CE OI unavailable for PCR")

    return {
        "ce_oi": ce_oi,
        "pe_oi": pe_oi,
        "pcr": round(pe_oi / ce_oi, 3)
    }


def get_atm_quotes(chain, quotes, spot_price):
    data = chain.copy()

    # Angel One instrument master stores strike in paise.
    data["strike"] = pd.to_numeric(
        data["strike"], errors="coerce"
    ) / 100.0

    data = data.dropna(subset=["strike"])
    data = data[data["strike"] > 0]

    # Choose a strike with both CE and PE contracts.
    paired = data.groupby("strike")["option_type"].nunique()
    strikes = paired[paired == 2].index.tolist()

    if not strikes:
        raise ValueError("No matching CE and PE strikes")

    atm = min(strikes, key=lambda value: abs(value - spot_price))
    selected = data[data["strike"] == atm]
    result = {}

    for option_type in ["CE", "PE"]:
        contract = selected[
            selected["option_type"] == option_type
        ].iloc[0]

        quote = quotes[str(contract["token"])].copy()

        if quote["ltp"] <= 0:
            raise ValueError("Invalid ATM " + option_type + " LTP")

        quote["option_type"] = option_type
        quote["strike"] = float(atm)
        result[option_type] = quote

    return result, float(atm)


def analyse_stock_options(client, universe, underlying):
    underlying = str(underlying).upper().strip()

    if underlying.endswith("-EQ"):
        underlying = underlying[:-3]

    cash_symbol = underlying + "-EQ"
    spot_token = get_spot_token(universe["cash"], cash_symbol)

    spot = get_spot_price(client, cash_symbol, spot_token)

    candles = get_historical_candles(
        client,
        spot_token,
        interval=CANDLE_INTERVAL,
        days=CANDLE_DAYS,
        exchange="NSE"
    )

    if len(candles) < 50:
        raise ValueError("Not enough candles for " + underlying)

    close = pd.to_numeric(candles["close"], errors="coerce")
    close = close.dropna()

    if len(close) < 50:
        raise ValueError("Not enough valid closing prices")

    ema20 = float(close.ewm(span=20, adjust=False).mean().iloc[-1])
    ema50 = float(close.ewm(span=50, adjust=False).mean().iloc[-1])

    chain, expiry = get_expiry_chain(
        universe["options"], underlying
    )

    lot_size, lot_verified = get_contract_lot_size(chain)
    quotes = get_full_quotes_batch(client, chain)
    pcr_data = calculate_full_expiry_pcr(chain, quotes)

    atm_quotes, atm = get_atm_quotes(chain, quotes, spot)
    ce = atm_quotes["CE"]
    pe = atm_quotes["PE"]

    signal = generate_options_signal(
        spot_price=float(spot),
        spot_ema20=ema20,
        spot_ema50=ema50,
        ce_quote=ce,
        pe_quote=pe,
        pcr=pcr_data["pcr"]
    )

    expiry_date = expiry.date()

    signal["greeks"] = {
        "CE": calculate_option_greeks(
            spot=spot, strike=atm, premium=ce["ltp"],
            expiry=expiry_date, option_type="CE"
        ),
        "PE": calculate_option_greeks(
            spot=spot, strike=atm, premium=pe["ltp"],
            expiry=expiry_date, option_type="PE"
        )
    }

    signal["underlying"] = underlying
    signal["spot_price"] = float(spot)
    signal["expiry"] = expiry_date.isoformat()
    signal["atm_strike"] = atm
    signal["pcr"] = pcr_data["pcr"]
    signal["atm_ce"] = ce
    signal["atm_pe"] = pe
    signal["lot_size"] = lot_size if lot_verified else None
    signal["automatic_orders"] = False

    # Do not calculate per-lot strategies with an unknown lot size.
    if lot_verified:
        signal["selling_strategies"] = generate_selling_strategies(
            chain=chain,
            quotes=quotes,
            spot_price=spot,
            lot_size=lot_size
        )
    else:
        signal["selling_strategies"] = {
            "strategies": [],
            "warnings": ["Lot size could not be verified."]
        }

    return signal


def run_live_options_scan(batch=0):
    batch = int(batch)

    if batch < 0:
        raise ValueError("Batch cannot be negative")

    # Scan one F&O batch first. Do not scan every option chain.
    fo = run_fo_breakout_scan(batch=batch)

    if fo.get("status") == "error":
        raise RuntimeError(fo.get("message", "F&O scan failed"))

    rows = fo.get("signals") or fo.get("results") or []

    allowed = {
        "EARLY_BREAKOUT",
        "CONFIRMED_BREAKOUT",
        "EARLY_BREAKDOWN",
        "CONFIRMED_BREAKDOWN"
    }

    candidates = {}

    for row in rows:
        kind = str(row.get("signal", "")).upper()

        if kind not in allowed:
            continue

        symbol = str(row.get("symbol", "")).upper().strip()

        if symbol.endswith("-EQ"):
            symbol = symbol[:-3]

        if symbol:
            candidates[symbol] = kind

    results = []
    errors = []

    if candidates:
        universe = get_universe()
        client = create_client()

        for symbol, fo_signal in candidates.items():
            try:
                result = analyse_stock_options(
                    client, universe, symbol
                )

                result["fo_signal"] = fo_signal
                results.append(result)

            except Exception as error:
                errors.append({
                    "symbol": symbol,
                    "message": str(error)
                })

    return {
        "status": "success",
        "batch": batch,
        "next_batch": fo.get("next_batch"),
        "scanned_stocks": fo.get("scanned_stocks", 0),
        "total_stocks": fo.get("total_stocks", 0),
        "candidate_count": len(candidates),
        "results": results,
        "errors": errors,
        "fo_errors": fo.get("errors") or [],
        "automatic_orders": False
    }


if __name__ == "__main__":
    print(run_live_options_scan(batch=0))
