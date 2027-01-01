
import requests
import pandas as pd

MASTER_URL = (
    "https://margincalculator.angelone.in/"
    "OpenAPI_File/files/OpenAPIScripMaster.json"
)


def download_master():
    response = requests.get(MASTER_URL, timeout=60)
    response.raise_for_status()

    data = response.json()

    if not isinstance(data, list) or not data:
        raise ValueError("Angel One instrument master is empty")

    return pd.DataFrame(data)


def get_cash_universe(master):
    df = master.copy()

    required = ["exch_seg", "symbol", "token"]
    if not all(col in df.columns for col in required):
        raise ValueError("Cash master columns are missing")

    exchange = df["exch_seg"].astype(str).str.upper().str.strip()
    symbol = df["symbol"].astype(str).str.upper().str.strip()

    cash = df[
        exchange.isin(["NSE", "NSE_CM", "NSECM"]) &
        symbol.str.endswith("-EQ") &
        ~symbol.str.contains("NSETEST", regex=False)
    ].copy()

    cash = cash[["symbol", "token"]]
    cash = cash.drop_duplicates(subset=["symbol"])

    return cash.sort_values("symbol").reset_index(drop=True)


def get_fo_universe(master):
    df = master.copy()

    required = ["exch_seg", "symbol", "token", "instrumenttype"]
    if not all(col in df.columns for col in required):
        raise ValueError("Futures master columns are missing")

    exchange = df["exch_seg"].astype(str).str.upper().str.strip()
    instrument = df["instrumenttype"].astype(str).str.upper().str.strip()
    symbol = df["symbol"].astype(str).str.upper().str.strip()

    fo = df[
        exchange.isin(["NFO", "NFO_FO", "NFOFO"]) &
        instrument.isin(["FUTSTK", "FUTIDX"]) &
        ~symbol.str.contains("NSETEST|NFO_TEST", regex=True)
    ].copy()

    fo = fo[["symbol", "token", "instrumenttype"]]
    fo = fo.drop_duplicates(subset=["symbol", "token"])

    return fo.sort_values("symbol").reset_index(drop=True)


def get_options_universe(master):
    df = master.copy()

    required = [
        "exch_seg", "symbol", "token",
        "instrumenttype", "expiry", "strike"
    ]

    if not all(col in df.columns for col in required):
        raise ValueError("Options master columns are missing")

    exchange = df["exch_seg"].astype(str).str.upper().str.strip()
    instrument = df["instrumenttype"].astype(str).str.upper().str.strip()
    symbol = df["symbol"].astype(str).str.upper().str.strip()

    options = df[
        exchange.isin(["NFO", "NFO_FO", "NFOFO"]) &
        instrument.isin(["OPTSTK", "OPTIDX"]) &
        symbol.str.endswith(("CE", "PE")) &
        ~symbol.str.contains("NSETEST|NFO_TEST", regex=True)
    ].copy()

    # Preserve actual contract lot size from Angel One master.
    lot_column = None

    for column in ["lotsize", "lot_size", "lotSize", "market_lot"]:
        if column in options.columns:
            lot_column = column
            break

    if lot_column:
        options["lot_size"] = pd.to_numeric(
            options[lot_column], errors="coerce"
        )
    else:
        options["lot_size"] = float("nan")

    options = options[
        [
            "symbol", "token", "instrumenttype",
            "expiry", "strike", "option_type"
        ]
    ] if "option_type" in options.columns else options

    options["option_type"] = symbol.loc[options.index].str[-2:]

    options["strike"] = pd.to_numeric(
        options["strike"], errors="coerce"
    )

    options = options.dropna(subset=["strike", "expiry"])
    options = options.drop_duplicates(subset=["symbol", "token"])

    return options.sort_values(
        ["symbol", "expiry", "strike"]
    ).reset_index(drop=True)


def get_universe():
    master = download_master()

    cash = get_cash_universe(master)
    fo = get_fo_universe(master)
    options = get_options_universe(master)

    return {
        "cash": cash,
        "fo": fo,
        "options": options,
        "cash_count": len(cash),
        "fo_count": len(fo),
        "options_count": len(options)
    }


if __name__ == "__main__":
    universe = get_universe()

    print("GTI PRO V8 UNIVERSE TEST")
    print("Cash stocks:", universe["cash_count"])
    print("F&O Futures:", universe["fo_count"])
    print("F&O Options:", universe["options_count"])

    print("\nCash samples:")
    print(universe["cash"].head(5).to_string(index=False))

    print("\nFutures samples:")
    print(universe["fo"].head(5).to_string(index=False))

    print("\nOptions samples with lot size:")
    print(
        universe["options"][
            ["symbol", "token", "strike", "option_type", "lot_size"]
        ].head(10).to_string(index=False)
    )

    print("\nLot size available:",
          universe["options"]["lot_size"].notna().sum())
