
import pandas as pd


def select_option_contracts(
    options,
    underlying,
    spot_price,
    expiry=None,
    strike_count=5
):
    """
    Select CE and PE contracts around ATM.

    strike_count=5 means up to 5 strikes
    below and 5 strikes above ATM.
    """

    if options is None or options.empty:
        raise ValueError("Options list is empty")

    if spot_price <= 0:
        raise ValueError("Spot price must be positive")

    required = [
        "symbol",
        "token",
        "instrumenttype",
        "expiry",
        "strike",
        "option_type"
    ]

    missing = [
        col for col in required
        if col not in options.columns
    ]

    if missing:
        raise ValueError(
            f"Missing columns: {missing}"
        )

    data = options.copy()

    data["expiry_date"] = pd.to_datetime(
        data["expiry"],
        format="%d%b%Y",
        errors="coerce"
    )

    data["strike"] = pd.to_numeric(
        data["strike"],
        errors="coerce"
    )

    data = data.dropna(
        subset=["expiry_date", "strike"]
    )

    underlying = str(underlying).upper().strip()

    # Match the underlying name at the start
    # of the option symbol.
    data = data[
        data["symbol"].str.upper().str.startswith(
            underlying
        )
    ].copy()

    if data.empty:
        raise ValueError(
            f"No options found for {underlying}"
        )

    if expiry:
        requested_expiry = pd.to_datetime(
            expiry,
            errors="coerce"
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
            raise ValueError(
                "No upcoming expiry found"
            )

        selected_expiry = valid_expiries[0]

        data = data[
            data["expiry_date"] == selected_expiry
        ]

    if data.empty:
        raise ValueError(
            "No contracts found for selected expiry"
        )

    strikes = sorted(data["strike"].unique())

    atm_strike = min(
        strikes,
        key=lambda value: abs(value - spot_price)
    )

    strike_index = strikes.index(atm_strike)

    start = max(0, strike_index - strike_count)
    end = min(
        len(strikes),
        strike_index + strike_count + 1
    )

    selected_strikes = strikes[start:end]

    result = data[
        data["strike"].isin(selected_strikes) &
        data["option_type"].isin(["CE", "PE"])
    ].copy()

    result["moneyness"] = result["strike"].apply(
        lambda strike: (
            "ATM" if strike == atm_strike
            else "ITM" if (
                (result.loc[
                    result["strike"] == strike,
                    "option_type"
                ].iloc[0] == "CE" and strike < spot_price)
                or
                (result.loc[
                    result["strike"] == strike,
                    "option_type"
                ].iloc[0] == "PE" and strike > spot_price)
            )
            else "OTM"
        )
    )

    return result.sort_values(
        ["strike", "option_type"]
    ).reset_index(drop=True)
