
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
        raise ValueError("Instrument master columns are missing")

    exchange = df["exch_seg"].astype(str).str.upper().str.strip()
    symbol = df["symbol"].astype(str).str.upper().str.strip()

    cash = df[
        exchange.isin(["NSE", "NSE_CM", "NSECM"]) &
symbol.str.endswith("-EQ") &
~symbol.str.contains("NSETEST", regex=False)
    ].copy()

    cash = cash[["symbol", "token"]]
    cash = cash.drop_duplicates(subset=["symbol"])
    cash = cash.sort_values("symbol").reset_index(drop=True)

    return cash


def get_fo_universe(master):
    df = master.copy()

    required = ["exch_seg", "symbol", "token", "instrumenttype"]
    if not all(col in df.columns for col in required):
        raise ValueError("Instrument master columns are missing")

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
    fo = fo.sort_values("symbol").reset_index(drop=True)

    return fo


def get_universe():
    master = download_master()

    cash = get_cash_universe(master)
    fo = get_fo_universe(master)

    return {
        "cash": cash,
        "fo": fo,
        "cash_count": len(cash),
        "fo_count": len(fo)
    }


if __name__ == "__main__":
    universe = get_universe()

    print("GTI PRO V8 UNIVERSE TEST")
    print("Cash stocks:", universe["cash_count"])
    print("F&O Futures:", universe["fo_count"])

    print("\nCash samples:")
    print(universe["cash"].head(10).to_string(index=False))

    print("\nF&O samples:")
    print(universe["fo"].head(10).to_string(index=False))
