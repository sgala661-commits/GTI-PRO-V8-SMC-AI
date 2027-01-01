
def _prepare_chain(chain):
    data = chain.copy()

    data["option_type"] = (
        data["option_type"].astype(str).str.upper()
    )

    # Angel One master stores strike multiplied by 100.
    data["strike"] = (
        data["strike"].astype(float) / 100.0
    )

    data["token"] = data["token"].astype(str)

    return data


def _get_quote(quotes, token):
    quote = quotes.get(str(token))

    if not isinstance(quote, dict):
        return None

    try:
        ltp = float(quote.get("ltp", 0))
        oi = float(quote.get("oi", 0))
        volume = float(quote.get("volume", 0))
    except (TypeError, ValueError):
        return None

    if ltp <= 0 or oi <= 0 or volume <= 0:
        return None

    return {
        "ltp": ltp,
        "oi": oi,
        "volume": volume
    }


def _find_contract(data, quotes, option_type, condition):
    selected = data[
        (data["option_type"] == option_type)
        & condition(data["strike"])
    ].copy()

    if selected.empty:
        return None

    selected = selected.sort_values("strike")

    for _, row in selected.iterrows():
        quote = _get_quote(quotes, row["token"])

        if quote is None:
            continue

        return {
            "symbol": str(row.get("symbol", "")),
            "token": str(row["token"]),
            "option_type": option_type,
            "strike": float(row["strike"]),
            "premium": quote["ltp"],
            "oi": quote["oi"],
            "volume": quote["volume"]
        }

    return None


def _make_spread(strategy_name, short_leg, hedge_leg, lot_size=1):
    if not short_leg or not hedge_leg:
        return None

    credit = short_leg["premium"] - hedge_leg["premium"]
    width = abs(short_leg["strike"] - hedge_leg["strike"])

    if credit <= 0 or width <= 0 or credit >= width:
        return None

    max_profit = credit
    max_loss = width - credit

    if short_leg["option_type"] == "CE":
        breakeven = short_leg["strike"] + credit
    else:
        breakeven = short_leg["strike"] - credit

    lot_size = max(1, int(lot_size))

    return {
        "strategy": strategy_name,
        "status": "AVAILABLE",
        "legs": [
            {
                "action": "SELL",
                **short_leg
            },
            {
                "action": "BUY",
                **hedge_leg
            }
        ],
        "net_credit_per_unit": round(credit, 2),
        "max_profit_per_unit": round(max_profit, 2),
        "max_loss_per_unit": round(max_loss, 2),
        "breakeven": round(breakeven, 2),
        "lot_size": lot_size,
        "max_profit_per_lot": round(max_profit * lot_size, 2),
        "max_loss_per_lot": round(max_loss * lot_size, 2),
        "risk_reward": round(max_profit / max_loss, 3)
    }


def _make_iron_condor(call_spread, put_spread, lot_size=1):
    if not call_spread or not put_spread:
        return None

    call_credit = call_spread["net_credit_per_unit"]
    put_credit = put_spread["net_credit_per_unit"]

    total_credit = call_credit + put_credit

    call_loss = call_spread["max_loss_per_unit"]
    put_loss = put_spread["max_loss_per_unit"]

    max_loss = max(call_loss, put_loss)

    if total_credit <= 0 or max_loss <= 0:
        return None

    short_call = call_spread["legs"][0]["strike"]
    short_put = put_spread["legs"][0]["strike"]

    lot_size = max(1, int(lot_size))

    return {
        "strategy": "IRON_CONDOR",
        "status": "AVAILABLE",
        "legs": (
            call_spread["legs"] + put_spread["legs"]
        ),
        "net_credit_per_unit": round(total_credit, 2),
        "max_profit_per_unit": round(total_credit, 2),
        "max_loss_per_unit": round(max_loss, 2),
        "lower_breakeven": round(
            short_put - total_credit, 2
        ),
        "upper_breakeven": round(
            short_call + total_credit, 2
        ),
        "lot_size": lot_size,
        "max_profit_per_lot": round(
            total_credit * lot_size, 2
        ),
        "max_loss_per_lot": round(
            max_loss * lot_size, 2
        ),
        "risk_reward": round(
            total_credit / max_loss, 3
        )
    }


def generate_selling_strategies(
    chain,
    quotes,
    spot_price,
    lot_size=1
):
    """
    Builds defined-risk option selling structures.

    Returns:
        Bear Call Spread
        Bull Put Spread
        Iron Condor

    All calculations use option premiums per unit.
    No automatic orders are placed.
    """

    result = {
        "status": "success",
        "spot_price": None,
        "strategies": [],
        "warnings": [
            "Strategies are theoretical calculations, not trade advice.",
            "Actual brokerage, taxes, slippage and margin are excluded.",
            "Verify lot size before using per-lot calculations."
        ]
    }

    try:
        spot_price = float(spot_price)
        lot_size = int(lot_size)

        if spot_price <= 0 or lot_size <= 0:
            raise ValueError("Invalid spot price or lot size")

        if not isinstance(quotes, dict):
            raise ValueError("Invalid option quotes")

        data = _prepare_chain(chain)

        result["spot_price"] = spot_price

        # Select short strikes approximately 1% OTM.
        short_call = _find_contract(
            data,
            quotes,
            "CE",
            lambda strike: strike >= spot_price * 1.01
        )

        short_put = _find_contract(
            data,
            quotes,
            "PE",
            lambda strike: strike <= spot_price * 0.99
        )

        call_spread = None
        put_spread = None

        if short_call:
            # Protective CE must have a higher strike.
            long_call = _find_contract(
                data,
                quotes,
                "CE",
                lambda strike: strike > short_call["strike"]
            )

            call_spread = _make_spread(
                "BEAR_CALL_SPREAD",
                short_call,
                long_call,
                lot_size
            )

            if call_spread:
                result["strategies"].append(call_spread)

        if short_put:
            # Protective PE must have a lower strike.
            long_put = _find_contract(
                data,
                quotes,
                "PE",
                lambda strike: strike < short_put["strike"]
            )

            put_spread = _make_spread(
                "BULL_PUT_SPREAD",
                short_put,
                long_put,
                lot_size
            )

            if put_spread:
                result["strategies"].append(put_spread)

        iron_condor = _make_iron_condor(
            call_spread,
            put_spread,
            lot_size
        )

        if iron_condor:
            result["strategies"].append(iron_condor)

        if not result["strategies"]:
            result["warnings"].append(
                "No valid hedged selling strategy found. "
                "Check option chain, premiums and OI."
            )

        return result

    except (TypeError, ValueError, KeyError) as error:
        result["status"] = "error"
        result["warnings"].append(str(error))
        return result
