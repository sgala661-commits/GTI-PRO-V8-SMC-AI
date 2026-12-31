
from market_data import create_client
from live_options import get_spot_price


def main():
    print("=" * 50)
    print("GTI PRO V8 - LIVE SPOT TEST")
    print("=" * 50)

    client = create_client()

    price = get_spot_price(
        client,
        "360ONE-EQ",
        "13061"
    )

    print("Symbol: 360ONE-EQ")
    print("Live LTP:", price)
    print("SUCCESS: Angel One LTP received")


if __name__ == "__main__":
    main()
  
