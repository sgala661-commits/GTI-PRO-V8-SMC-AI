
def get_live_ltp(client, exchange, symbol, token):
    response = client.ltpData(
        exchange,
        str(symbol),
        str(token)
    )

    if not isinstance(response, dict):
        raise RuntimeError("Invalid Angel One response")

    if not response.get("status"):
        raise RuntimeError(
            "Angel One LTP error: "
            + str(response.get("message", "Unknown error"))
        )

    data = response.get("data") or {}
    ltp = float(data.get("ltp") or 0)

    if ltp <= 0:
        raise ValueError(
            f"Invalid LTP for {symbol}"
        )

    return ltp


def get_spot_price(client, symbol, token):
    return get_live_ltp(
        client,
        "NSE",
        symbol,
        token
    )


def get_option_ltp(client, symbol, token):
    return get_live_ltp(
        client,
        "NFO",
        symbol,
        token
    )
