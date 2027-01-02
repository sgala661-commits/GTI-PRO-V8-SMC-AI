import os
import json
import time
import threading
import requests
import pandas as pd

MASTER_URL = (
    "https://margincalculator.angelbroking.com/"
    "OpenAPI_File/files/OpenAPIScripMaster.json"
)

CACHE_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "OpenAPIScripMaster.json"
)

CACHE_SECONDS = 86400

_master_cache = None
_cache_time = 0
_lock = threading.Lock()


def validate_master(data):
    if not isinstance(data, list) or not data:
        raise ValueError("Instrument master is empty")

    required = {
        "exch_seg",
        "symbol",
        "token",
        "instrumenttype"
    }

    if not required.issubset(data[0].keys()):
        raise ValueError("Invalid master file columns")

    return pd.DataFrame(data)


def download_master():
    global _master_cache, _cache_time

    with _lock:
        now = time.time()

        # Use memory cache for 24 hours
        if (
            _master_cache is not None
            and now - _cache_time < CACHE_SECONDS
        ):
            return _master_cache.copy()

        try:
            response = requests.get(
                MASTER_URL,
                timeout=60
            )

            response.raise_for_status()
            data = response.json()

            master = validate_master(data)

            # Save successful download as backup
            try:
                temp_file = CACHE_FILE + ".tmp"

                with open(
                    temp_file, "w", encoding="utf-8"
                ) as f:
                    json.dump(data, f)

                os.replace(temp_file, CACHE_FILE)

            except OSError as e:
                print("Master backup save error:", e)

            _master_cache = master
            _cache_time = now

            print("Angel master download SUCCESS")

            return master.copy()

        except Exception as e:
            print("Angel master download failed:", e)

            # Use previous memory cache
            if _master_cache is not None:
                print("Using memory backup")
                return _master_cache.copy()

            # Use local backup file
            if os.path.exists(CACHE_FILE):
                try:
                    with open(
                        CACHE_FILE,
                        "r",
                        encoding="utf-8"
                    ) as f:
                        data = json.load(f)

                    master = validate_master(data)

                    _master_cache = master
                    _cache_time = time.time()

                    print("Using local master backup")

                    return master.copy()

                except Exception as backup_error:
                    print("Backup error:", backup_error)

            raise RuntimeError(
                "Angel master unavailable and no valid "
                "local backup exists. "
                f"Original error: {e}"
            )


def get_cash_universe(master):
    df = master.copy()

    required = ["exch_seg", "symbol", "token"]

    if not all(c in df.columns for c in required):
        raise ValueError("Cash master columns missing")

    exchange = (
        df["exch_seg"]
        .astype(str).str.upper().str.strip()
    )

    symbol = (
        df["symbol"]
        .astype(str).str.upper().str.strip()
    )

    cash = df[
        exchange.isin(["NSE", "NSE_CM", "NSECM"])
        & symbol.str.endswith("-EQ")
        & ~symbol.str.contains("NSETEST", regex=False)
    ].copy()

    cash["symbol"] = symbol.loc[cash.index]

    cash = cash[["symbol", "token"]]

    cash = cash.drop_duplicates(subset=["symbol"])

    return cash.sort_values(
        "symbol"
    ).reset_index(drop=True)


def get_fo_universe(master):
    df = master.copy()

    required = [
        "exch_seg", "symbol",
        "token", "instrumenttype"
    ]

    if not all(c in df.columns for c in required):
        raise ValueError("Futures columns missing")

    exchange = (
        df["exch_seg"]
        .astype(str).str.upper().str.strip()
    )

    instrument = (
        df["instrumenttype"]
        .astype(str).str.upper().str.strip()
    )

    symbol = (
        df["symbol"]
        .astype(str).str.upper().str.strip()
    )

    fo = df[
        exchange.isin(["NFO", "NFO_FO", "NFOFO"])
        & instrument.isin(["FUTSTK", "FUTIDX"])
        & ~symbol.str.contains("NSETEST|NFO_TEST")
    ].copy()

    fo = fo[["symbol", "token", "instrumenttype"]]

    fo = fo.drop_duplicates(subset=["symbol", "token"])

    return fo.sort_values(
        "symbol"
    ).reset_index(drop=True)


def get_options_universe(master):
    df = master.copy()

    required = [
        "exch_seg", "symbol", "token",
        "instrumenttype", "expiry", "strike"
    ]

    if not all(c in df.columns for c in required):
        raise ValueError("Options columns missing")

    exchange = (
        df["exch_seg"]
        .astype(str).str.upper().str.strip()
    )

    instrument = (
        df["instrumenttype"]
        .astype(str).str.upper().str.strip()
    )

    symbol = (
        df["symbol"]
        .astype(str).str.upper().str.strip()
    )

    options = df[
        exchange.isin(["NFO", "NFO_FO", "NFOFO"])
        & instrument.isin(["OPTSTK", "OPTIDX"])
        & symbol.str.endswith(("CE", "PE"))
        & ~symbol.str.contains("NSETEST|NFO_TEST")
    ].copy()

    options["option_type"] = (
        symbol.loc[options.index].str[-2:]
    )

    options["lot_size"] = float("nan")

    for column in [
        "lotsize", "lot_size",
        "lotSize", "market_lot"
    ]:
        if column in options.columns:
            options["lot_size"] = pd.to_numeric(
                options[column], errors="coerce"
            )
            break

    options["strike"] = pd.to_numeric(
        options["strike"], errors="coerce"
    )

    options = options.dropna(
        subset=["strike", "expiry"]
    )

    options = options.drop_duplicates(
        subset=["symbol", "token"]
    )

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
    print("Futures:", universe["fo_count"])
    print("Options:", universe["options_count"])

    print(universe["cash"].head())
    print(universe["fo"].head())
    print(universe["options"].head())
