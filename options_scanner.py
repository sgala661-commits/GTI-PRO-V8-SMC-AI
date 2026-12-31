
import pandas as pd


def select_option_contracts(
    options,
    underlying,
    spot_price,
    expiry=None,
    strike_count=5
):
    if options is None or options.empty:
        raise ValueError("Options list is empty")

    if spot_price <= 0:
        raise ValueError("Spot price must be positive")

    required = [
        "symbol", "token", "instrumenttype",
        "expiry", "strike", "option_type"
    ]

    missing = [
        col for col in required
        if col not in options.columns
    ]

    if missing:
        raise ValueError(f"Missing columns: {missing}")

    data = options.copy()

    data["symbol"] = data["symbol"].astype(str).str.upper()
    data["option_type"] = data["option_type"].astype(str).str.upper()

    data["expiry_date"] = pd.to_datetime(
        data["expiry"],
        format="%d%b%Y",
        errors="coerce"
    )

    # Angel One master stores strike multiplied by 100.
    data["strike"] = pd.to_numeric(
        data["strike"], errors="coerce"
    ) / 100.0

    data = data.dropna(
        subset=["expiry_date", "strike"]
    )

    underlying = str(underlying).upper().strip()

    data = data[
        data["symbol"].str.startswith(underlying)
    ].copy()

    if data.empty:
        raise ValueError(
            f"No options found for {underlying}"
        )

    if expiry:
        requested_expiry = pd.to_datetime(
            expiry, errors="coerce"
        )

        if pd.isna(requested_expiry):
            raise ValueError("Invalid expiry date")

        data = data[
            data["expiry_date"] == requested_expiry
        ]
    else:
        today = pd.Timestamp.now().normalize()

        valid_expiries = sorted(
            data.loc[
                data["expiry_date"] >= today,
                "expiry_date"
            ].unique()
        )

        if not valid_expiries:
            raise ValueError("No upcoming expiry found")

        data = data[
            data["expiry_date"] == valid_expiries[0]
        ]

    if data.empty:
        raise ValueError("No contracts for selected expiry")

    strikes = sorted(data["strike"].unique())

    atm_strike = min(
        strikes,
        key=lambda value: abs(value - spot_price)
    )

    atm_index = strikes.index(atm_strike)

    start = max(0, atm_index - strike_count)
    end = min(len(strikes), atm_index + strike_count + 1)

    selected_strikes = strikes[start:end]

    result = data[
        data["strike"].isin(selected_strikes) &
        data["option_type"].isin(["CE", "PE"])
    ].copy()

    def classify(row):
        if row["strike"] == atm_strike:
            return "ATM"

        if row["option_type"] == "CE":
            return "ITM" if row["strike"] < spot_price else "OTM"

        return "ITM" if row["strike"] > spot_price else "OTM"

    result["moneyness"] = result.apply(classify, axis=1)

    return result.sort_values(
        ["strike", "option_type"]
    ).reset_index(drop=True)
