
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd

from universe import get_universe
from market_data import create_client, get_historical_candles
from live_options import get_spot_price
from options_signal_engine import generate_options_signal
from options_greeks import calculate_option_greeks
from options_selling_engine import generate_selling_strategies


IST = ZoneInfo("Asia/Kolkata")

UNDERLYING = "360ONE"
CASH_SYMBOL = "360ONE-EQ"
CANDLE_INTERVAL = "FIVE_MINUTE"
CANDLE_DAYS = 5
BATCH_SIZE = 50


def get_spot_token(cash_universe, symbol):
    rows = cash_universe[
        cash_universe["symbol"].astype(str).str.upper() == symbol
    ]

    if rows.empty:
        raise ValueError("Spot symbol not found: " + symbol)

    return str(rows.iloc[0]["token"])


def get_expiry_chain(options, underlying):
    data = options.copy()

    data["symbol"] = data["symbol"].astype(str).str.upper()
    data["option_type"] = data["option_type"].astype(str).str.upper()

    data["expiry_date"] = pd.to_datetime(
        data["expiry"],
        format="%d%b%Y",
        errors="coerce"
    )

    data = data.dropna(subset=["expiry_date"])

    data = data[
        data["symbol"].str.startswith(underlying.upper())
        & data["option_type"].isin(["CE", "PE"])
    ].copy()

    today = datetime.now(IST).date()

    data = data[
        data["expiry_date"].dt.date >= today
    ]

    if data.empty:
        raise ValueError("No upcoming options expiry found")

    expiry = data["expiry_date"].min()

    chain = data[
        data["expiry_date"] == expiry
    ].copy()

    if chain.empty:
        raise ValueError("Selected expiry chain is empty")

    return chain, expiry


def get_contract_lot_size(chain):
    possible_columns = [
        "lotsize",
        "lot_size",
        "lotSize",
        "market_lot",
        "marketLot"
    ]

    for column in possible_columns:
        if column in chain.columns:
            values = pd.to_numeric(
                chain[column], errors="coerce"
            ).dropna()

            values = values[values > 0]

            if not values.empty:
                unique_values = values.unique()

                if len(unique_values) == 1:
                    return int(unique_values[0]), True

    return 1, False


def get_full_quotes_batch(client, contracts):
    quotes_by_token = {}

    tokens = (
        contracts["token"]
        .astype(str)
        .drop_duplicates()
        .tolist()
    )

    for start in range(0, len(tokens), BATCH_SIZE):
        batch = tokens[start:start + BATCH_SIZE]

        response = client.getMarketData(
            "FULL",
            {"NFO": batch}
        )

        if not isinstance(response, dict) or not response.get("status"):
            raise RuntimeError(
                "Options FULL quote request failed: "
                + str(
                    response.get("message", "Unknown error")
                    if isinstance(response, dict)
                    else "Invalid response"
                )
            )

        data = response.get("data") or {}
        fetched = data.get("fetched") or []

        for item in fetched:
            token = str(item.get("symbolToken", ""))

            if not token:
                continue

            quotes_by_token[token] = {
                "symbol": item.get("tradingSymbol", ""),
                "token": token,
                "ltp": float(item.get("ltp") or 0),
                "oi": float(item.get("opnInterest") or 0),
                "volume": float(item.get("tradeVolume") or 0),
                "buy_quantity": float(item.get("totBuyQuan") or 0),
                "sell_quantity": float(item.get("totSellQuan") or 0)
            }

        unfetched = data.get("unfetched") or []

        if unfetched:
            raise RuntimeError(
                "Some option contracts were not fetched: "
                + str(unfetched[:5])
            )

    missing = [
        token for token in tokens
        if token not in quotes_by_token
    ]

    if missing:
        raise RuntimeError(
            "Incomplete option chain quotes. Missing tokens: "
            + str(missing[:5])
        )

    return quotes_by_token


def calculate_full_expiry_pcr(chain, quotes):
    ce_oi = 0.0
    pe_oi = 0.0

    for _, contract in chain.iterrows():
        token = str(contract["token"])
        option_type = str(contract["option_type"]).upper()

        if token not in quotes:
            raise ValueError("Missing quote for PCR token: " + token)

        oi = quotes[token]["oi"]

        if option_type == "CE":
            ce_oi += oi
        elif option_type == "PE":
            pe_oi += oi

    if ce_oi <= 0:
        raise ValueError("Total CE OI unavailable for PCR")

    return {
        "ce_oi": ce_oi,
        "pe_oi": pe_oi,
        "pcr": round(pe_oi / ce_oi, 3)
    }


def get_atm_quotes(chain, quotes, spot_price):
    data = chain.copy()

    data["strike"] = pd.to_numeric(
        data["strike"], errors="coerce"
    ) / 100.0

    data = data.dropna(subset=["strike"])

    strikes = sorted(data["strike"].unique())

    if not strikes:
        raise ValueError("No valid option strikes")

    atm = min(
        strikes,
        key=lambda value: abs(value - spot_price)
    )

    atm_contracts = data[
        data["strike"] == atm
    ]

    result = {}

    for option_type in ["CE", "PE"]:
        selected = atm_contracts[
            atm_contracts["option_type"] == option_type
        ]

        if selected.empty:
            raise ValueError(
                "ATM " + option_type + " contract not found"
            )

        contract = selected.iloc[0]
        token = str(contract["token"])

        result[option_type] = quotes[token].copy()
        result[option_type]["option_type"] = option_type
        result[option_type]["strike"] = float(atm)

    return result, atm


def run_live_options_scan():
    print("=" * 60)
    print("GTI PRO V8 - OPTIONS BUYING + SELLING + GREEKS")
    print("=" * 60)

    print("\n1. Loading Angel One universe")

    universe = get_universe()

    print("Cash stocks:", universe["cash_count"])
    print("Options contracts:", universe["options_count"])

    spot_token = get_spot_token(
        universe["cash"],
        CASH_SYMBOL
    )

    print("\n2. Connecting to Angel One")

    client = create_client()

    print("Angel One login successful")

    print("\n3. Fetching live spot price")

    spot_price = get_spot_price(
        client,
        CASH_SYMBOL,
        spot_token
    )

    print("Spot:", spot_price)

    print("\n4. Fetching historical candles")

    candles = get_historical_candles(
        client,
        spot_token,
        interval=CANDLE_INTERVAL,
        days=CANDLE_DAYS,
        exchange="NSE"
    )

    if len(candles) < 50:
        raise ValueError("Not enough candles for EMA 20/50")

    close = candles["close"]

    ema20 = close.ewm(
        span=20,
        adjust=False
    ).mean().iloc[-1]

    ema50 = close.ewm(
        span=50,
        adjust=False
    ).mean().iloc[-1]

    print("EMA 20:", round(float(ema20), 2))
    print("EMA 50:", round(float(ema50), 2))

    print("\n5. Selecting nearest expiry chain")

    chain, expiry = get_expiry_chain(
        universe["options"],
        UNDERLYING
    )

    expiry_date = expiry.date()

    print("Underlying:", UNDERLYING)
    print("Expiry:", expiry_date)
    print("Expiry contracts:", len(chain))

    lot_size, lot_size_verified = get_contract_lot_size(chain)

    print("Lot size:", lot_size)
    print("Lot size verified:", lot_size_verified)

    print("\n6. Fetching full expiry option quotes")

    quotes = get_full_quotes_batch(
        client,
        chain
    )

    print("Quotes received:", len(quotes))

    print("\n7. Calculating full expiry PCR")

    pcr_data = calculate_full_expiry_pcr(
        chain,
        quotes
    )

    print("Total CE OI:", pcr_data["ce_oi"])
    print("Total PE OI:", pcr_data["pe_oi"])
    print("PCR:", pcr_data["pcr"])

    print("\n8. Selecting ATM CE and PE")

    atm_quotes, atm_strike = get_atm_quotes(
        chain,
        quotes,
        spot_price
    )

    ce_quote = atm_quotes["CE"]
    pe_quote = atm_quotes["PE"]

    print("ATM Strike:", atm_strike)
    print("CE:", ce_quote["symbol"], "LTP:", ce_quote["ltp"])
    print("PE:", pe_quote["symbol"], "LTP:", pe_quote["ltp"])

    print("\n9. Calculating option Greeks")

    ce_greeks = calculate_option_greeks(
        spot=spot_price,
        strike=atm_strike,
        premium=ce_quote["ltp"],
        expiry=expiry_date,
        option_type="CE"
    )

    pe_greeks = calculate_option_greeks(
        spot=spot_price,
        strike=atm_strike,
        premium=pe_quote["ltp"],
        expiry=expiry_date,
        option_type="PE"
    )

    print("CE Greeks:", ce_greeks)
    print("PE Greeks:", pe_greeks)

    print("\n10. Generating buying signal")

    signal = generate_options_signal(
        spot_price=spot_price,
        spot_ema20=float(ema20),
        spot_ema50=float(ema50),
        ce_quote=ce_quote,
        pe_quote=pe_quote,
        pcr=pcr_data["pcr"]
    )

    print("\n11. Calculating hedged selling strategies")

    selling = generate_selling_strategies(
        chain=chain,
        quotes=quotes,
        spot_price=spot_price,
        lot_size=lot_size
    )

    if not lot_size_verified:
        selling["warnings"].append(
            "Lot size not found in instrument master. "
            "Per-lot values currently use 1 unit only."
        )

    print("Selling strategies:", len(selling["strategies"]))

    signal["underlying"] = UNDERLYING
    signal["spot_price"] = float(spot_price)
    signal["expiry"] = expiry_date.isoformat()
    signal["atm_strike"] = float(atm_strike)
    signal["pcr"] = pcr_data["pcr"]

    signal["greeks"] = {
        "CE": ce_greeks,
        "PE": pe_greeks
    }

    signal["selling_strategies"] = selling

    signal["automatic_orders"] = False

    print("\n" + "=" * 60)
    print("GTI PRO V8 COMPLETE OPTIONS RESULT")
    print("=" * 60)

    print("Underlying:", UNDERLYING)
    print("Spot:", spot_price)
    print("Expiry:", expiry_date)
    print("ATM:", atm_strike)
    print("PCR:", pcr_data["pcr"])
    print("Buying signal:", signal["signal"])
    print("Confidence:", signal["confidence"])
    print("Selling strategies:", selling["strategies"])
    print("CE Greeks:", ce_greeks)
    print("PE Greeks:", pe_greeks)

    print("\nNo automatic orders placed.")
    print("COMPLETE OPTIONS SCAN COMPLETED")

    return signal


if __name__ == "__main__":
    run_live_options_scan()
