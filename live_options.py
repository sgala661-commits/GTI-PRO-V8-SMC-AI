
def get_live_ltp(client, exchange, symbol, token):
    response = client.ltpData(
        exchange,
        str(symbol),
        str(token)
    )

    if not isinstance(response, dict) or not response.get("status"):
        raise RuntimeError(
            "Angel One LTP error: "
            + str(response.get("message", "Unknown error"))
        )

    data = response.get("data") or {}
    ltp = float(data.get("ltp") or 0)

    if ltp <= 0:
        raise ValueError(f"Invalid LTP for {symbol}")

    return ltp


def get_spot_price(client, symbol, token):
    return get_live_ltp(client, "NSE", symbol, token)


def get_live_quote(client, exchange, symbol, token):
    response = client.getMarketData(
        "FULL",
        {exchange: [str(token)]}
    )

    if not isinstance(response, dict):
        raise RuntimeError("Invalid FULL quote response")

    if not response.get("status"):
        raise RuntimeError(
            "Angel One FULL quote error: "
            + str(response.get("message", "Unknown error"))
        )

    data = response.get("data") or {}
    fetched = data.get("fetched") or []

    if not fetched:
        unfetched = data.get("unfetched") or []
        raise RuntimeError(
            f"No quote received for {symbol}: {unfetched}"
        )

    quote = fetched[0]

    ltp = float(quote.get("ltp") or 0)

    if ltp <= 0:
        raise ValueError(f"Invalid LTP for {symbol}")

    return {
        "symbol": quote.get("tradingSymbol", symbol),
        "token": str(quote.get("symbolToken", token)),
        "exchange": exchange,
        "ltp": ltp,
        "open": float(quote.get("open") or 0),
        "high": float(quote.get("high") or 0),
        "low": float(quote.get("low") or 0),
        "close": float(quote.get("close") or 0),
        "volume": int(quote.get("tradeVolume") or 0),
        "oi": int(quote.get("opnInterest") or 0),
        "avg_price": float(quote.get("avgPrice") or 0),
        "buy_quantity": float(quote.get("totBuyQuan") or 0),
        "sell_quantity": float(quote.get("totSellQuan") or 0),
        "net_change": float(quote.get("netChange") or 0),
        "percent_change": float(quote.get("percentChange") or 0),
        "feed_time": quote.get("exchFeedTime"),
        "trade_time": quote.get("exchTradeTime")
    }


def get_option_quote(client, symbol, token):
    return get_live_quote(
        client,
        "NFO",
        symbol,
        token
    )


def get_option_ltp(client, symbol, token):
    quote = get_option_quote(client, symbol, token)
    return quote["ltp"]
