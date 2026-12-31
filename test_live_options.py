
from market_data import create_client
from live_options import get_spot_price, get_option_quote


def print_option_quote(label, symbol, token, quote):
    print("\n" + "=" * 50)
    print(label)
    print("=" * 50)

    print("Symbol:", symbol)
    print("Token:", token)
    print("LTP:", quote["ltp"])
    print("Volume:", quote["volume"])
    print("Open Interest:", quote["oi"])
    print("Open:", quote["open"])
    print("High:", quote["high"])
    print("Low:", quote["low"])
    print("Close:", quote["close"])
    print("Average Price:", quote["avg_price"])
    print("Buy Quantity:", quote["buy_quantity"])
    print("Sell Quantity:", quote["sell_quantity"])
    print("Change:", quote["net_change"])
    print("Change %:", quote["percent_change"])


def main():
    print("=" * 50)
    print("GTI PRO V8 - LIVE OPTIONS FULL QUOTE TEST")
    print("=" * 50)

    client = create_client()

    spot = get_spot_price(
        client,
        "360ONE-EQ",
        "13061"
    )

    print("\nSpot Symbol: 360ONE-EQ")
    print("Live Spot LTP:", spot)

    # Contracts selected from the tested options universe
    ce_symbol = "360ONE25JAN271000CE"
    ce_token = "67642"

    pe_symbol = "360ONE25JAN271100PE"
    pe_token = "78030"

    ce_quote = get_option_quote(
        client,
        ce_symbol,
        ce_token
    )

    print_option_quote(
        "LIVE CALL OPTION (CE)",
        ce_symbol,
        ce_token,
        ce_quote
    )

    pe_quote = get_option_quote(
        client,
        pe_symbol,
        pe_token
    )

    print_option_quote(
        "LIVE PUT OPTION (PE)",
        pe_symbol,
        pe_token,
        pe_quote
    )

    print("\n" + "=" * 50)
    print("SUCCESS: LIVE CE AND PE QUOTES RECEIVED")
    print("=" * 50)


if __name__ == "__main__":
    main()
