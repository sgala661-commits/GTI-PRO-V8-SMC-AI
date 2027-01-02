
import os
import json
import time
import threading

import requests
import pandas as pd


MASTER_URLS = [
    "https://margincalculator.angelone.in/OpenAPI_File/files/OpenAPIScripMaster.json",
    "https://margincalculator.angelbroking.com/OpenAPI_File/files/OpenAPIScripMaster.json",
]

CACHE_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "OpenAPIScripMaster.json",
)

CACHE_SECONDS = 86400

REQUEST_HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json,text/plain,*/*",
}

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
        "instrumenttype",
    }

    if not required.issubset(set(data[0].keys())):
        raise ValueError("Invalid master file columns")

    return pd.DataFrame(data)


def save_backup(data):
    temp_file = CACHE_FILE + ".tmp"

    with open(temp_file, "w", encoding="utf-8") as f:
        json.dump(data, f)

    os.replace(temp_file, CACHE_FILE)


def load_backup():
    if not os.path.exists(CACHE_FILE):
        return None

    with open(CACHE_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    return validate_master(data)


def download_master():
    global _master_cache, _cache_time

    with _lock:
        now = time.time()

        if (
            _master_cache is not None
            and now - _cache_time < CACHE_SECONDS
        ):
            return _master_cache.copy()

        errors = []

        for url in MASTER_URLS:
            try:
                response = requests.get(
                    url,
                    headers=REQUEST_HEADERS,
                    timeout=(15, 90),
                )

                response.raise_for_status()

                data = response.json()
                master = validate_master(data)

                try:
                    save_backup(data)
                    print("Instrument master backup saved")
                except Exception as e:
                    print("Backup save warning:", e)

                _master_cache = master
                _cache_time = time.time()

                print("Angel master download SUCCESS:", url)

                return master.copy()

            except Exception as e:
                errors.append(str(e))
                print("Master URL failed:", url, e)

        if _master_cache is not None:
            print("Using memory backup")
            return _master_cache.copy()

        try:
            backup = load_backup()

            if backup is not None:
                _master_cache = backup
                _cache_time = time.time()

                print("Using local master backup")

                return backup.copy()

        except Exception as e:
            print("Local backup error:", e)

        raise RuntimeError(
            "Angel master unavailable and no valid "
            "local backup exists. Errors: " + " | ".join(errors)
        )


def get_cash_universe(master):
    df = master.copy()

    required = ["exch_seg", "symbol", "token"]

    if not all(c in df.columns for c in required):
        raise ValueError("Cash master columns missing")

    exchange = (
        df["exch_seg"].astype(str).str.upper().str.strip()
    )

    symbol = (
        df["symbol"].astype(str).str.upper().str.strip()
    )

    mask = (
        exchange.isin(["NSE", "NSE_CM", "NSECM"])
        & symbol.str.endswith("-EQ")
        & ~symbol.str.contains("NSETEST", regex=False)
    )

    cash = df.loc[mask, ["symbol", "token"]].copy()

    cash["symbol"] = (
        cash["symbol"].astype(str).str.upper().str.strip()
    )

    cash = cash.drop_duplicates(subset=["symbol"])

    return cash.sort_values(
        "symbol"
    ).reset_index(drop=True)


def get_fo_universe(master):
    df = master.copy()

    required = [
        "exch_seg",
        "symbol",
        "token",
        "instrumenttype",
    ]

    if not all(c in df.columns for c in required):
        raise ValueError("Futures master columns missing")

    exchange = (
        df["exch_seg"].astype(str).str.upper().str.strip()
    )

    instrument = (
        df["instrumenttype"].astype(str).str.upper().str.strip()
    )

    symbol = (
        df["symbol"].astype(str).str.upper().str.strip()
    )

    mask = (
        exchange.isin(["NFO", "NFO_FO", "NFOFO"])
        & instrument.isin(["FUTSTK", "FUTIDX"])
        & ~symbol.str.contains("NSETEST|NFO_TEST")
    )

    futures = df.loc[
        mask, ["symbol", "token", "instrumenttype"]
    ].copy()

    futures = futures.drop_duplicates(
        subset=["symbol", "token"]
    )

    return futures.sort_values(
        "symbol"
    ).reset_index(drop=True)


def get_options_universe(master):
    df = master.copy()

    required = [
        "exch_seg",
        "symbol",
        "token",
        "instrumenttype",
        "expiry",
        "strike",
    ]

    if not all(c in df.columns for c in required):
        raise ValueError("Options master columns missing")

    exchange = (
        df["exch_seg"].astype(str).str.upper().str.strip()
    )

    instrument = (
        df["instrumenttype"].astype(str).str.upper().str.strip()
    )

    symbol = (
        df["symbol"].astype(str).str.upper().str.strip()
    )

    mask = (
        exchange.isin(["NFO", "NFO_FO", "NFOFO"])
        & instrument.isin(["OPTSTK", "OPTIDX"])
        & symbol.str.endswith(("CE", "PE"))
        & ~symbol.str.contains("NSETEST|NFO_TEST")
    )

    options = df.loc[mask].copy()

    options["symbol"] = symbol.loc[options.index]

    options["option_type"] = options["symbol"].str[-2:]

    options["lot_size"] = float("nan")

    for column in [
        "lotsize",
        "lot_size",
        "lotSize",
        "market_lot",
    ]:
        if column in options.columns:
            options["lot_size"] = pd.to_numeric(
                options[column],
                errors="coerce",
            )
            break

    options["strike"] = pd.to_numeric(
        options["strike"],
        errors="coerce",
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
    futures = get_fo_universe(master)
    options = get_options_universe(master)

    return {
        "cash": cash,
        "fo": futures,
        "options": options,
        "cash_count": len(cash),
        "fo_count": len(futures),
        "options_count": len(options),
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
