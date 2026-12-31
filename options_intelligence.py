
from datetime import datetime, timezone
import pandas as pd


def calculate_pcr(options_quotes):
    """
    Calculate PCR using total PE OI / total CE OI.
    Input: list of option quote dictionaries.
    """

    if not options_quotes:
        raise ValueError("Options quote data is empty")

    df = pd.DataFrame(options_quotes)

    required = ["option_type", "oi"]

    missing = [
        col for col in required
        if col not in df.columns
    ]

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    df["option_type"] = (
        df["option_type"].astype(str).str.upper()
    )

    df["oi"] = pd.to_numeric(
        df["oi"], errors="coerce"
    )

    df = df.dropna(subset=["oi"])
    df = df[df["oi"] >= 0]

    ce_oi = df.loc[
        df["option_type"] == "CE", "oi"
    ].sum()

    pe_oi = df.loc[
        df["option_type"] == "PE", "oi"
    ].sum()

    if ce_oi <= 0:
        raise ValueError("CE OI is zero; PCR cannot be calculated")

    pcr = pe_oi / ce_oi

    return {
        "ce_oi": int(ce_oi),
        "pe_oi": int(pe_oi),
        "pcr": round(float(pcr), 3)
    }


def calculate_oi_change(current_quotes, previous_quotes):
    """
    Compare current OI with previous OI snapshot.
    """

    if not current_quotes or not previous_quotes:
        raise ValueError("Current or previous OI data is empty")

    current = pd.DataFrame(current_quotes)
    previous = pd.DataFrame(previous_quotes)

    required = ["symbol", "oi"]

    for name, df in [
        ("current", current),
        ("previous", previous)
    ]:
        missing = [
            col for col in required
            if col not in df.columns
        ]

        if missing:
            raise ValueError(
                f"{name} data missing columns: {missing}"
            )

    current["oi"] = pd.to_numeric(
        current["oi"], errors="coerce"
    )

    previous["oi"] = pd.to_numeric(
        previous["oi"], errors="coerce"
    )

    current = current.dropna(subset=["oi"])
    previous = previous.dropna(subset=["oi"])

    merged = current[
        ["symbol", "oi"]
    ].merge(
        previous[["symbol", "oi"]],
        on="symbol",
        how="inner",
        suffixes=("_current", "_previous")
    )

    if merged.empty:
        raise ValueError("No matching option symbols for OI comparison")

    merged["oi_change"] = (
        merged["oi_current"] - merged["oi_previous"]
    )

    merged["oi_change_pct"] = (
        merged["oi_change"] /
        merged["oi_previous"].replace(0, pd.NA)
    ) * 100

    return merged


def interpret_pcr(pcr):
    """
    Basic PCR interpretation.
    These are heuristic ranges, not trading signals.
    """

    pcr = float(pcr)

    if pcr >= 1.3:
        return "BULLISH_BIAS"

    if pcr <= 0.7:
        return "BEARISH_BIAS"

    return "NEUTRAL"


def build_options_report(
    options_quotes,
    previous_quotes=None
):
    pcr_data = calculate_pcr(options_quotes)

    report = {
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "ce_oi": pcr_data["ce_oi"],
        "pe_oi": pcr_data["pe_oi"],
        "pcr": pcr_data["pcr"],
        "market_bias": interpret_pcr(
            pcr_data["pcr"]
        )
    }

    if previous_quotes:
        changes = calculate_oi_change(
            options_quotes,
            previous_quotes
        )

        report["oi_change"] = changes.to_dict(
            orient="records"
        )

    return report
