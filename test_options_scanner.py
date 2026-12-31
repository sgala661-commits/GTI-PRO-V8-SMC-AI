
from universe import get_universe
from options_scanner import select_option_contracts


def main():
    print("=" * 50)
    print("GTI PRO V8 - OPTIONS SCANNER TEST")
    print("=" * 50)

    universe = get_universe()
    options = universe["options"]

    # Test underlying
    underlying = "360ONE"

    # Test spot price only.
    # Later this will come from live Angel One data.
    spot_price = 1100

    selected = select_option_contracts(
        options=options,
        underlying=underlying,
        spot_price=spot_price,
        strike_count=5
    )

    print("\nUNDERLYING:", underlying)
    print("TEST SPOT PRICE:", spot_price)

    print("\nSELECTED OPTIONS")
    print(
        selected[
            [
                "symbol",
                "token",
                "expiry",
                "strike",
                "option_type",
                "moneyness"
            ]
        ].to_string(index=False)
    )

    print("\nOPTIONS SUMMARY")
    print(
        selected["option_type"].value_counts().to_string()
    )

    print("\nTEST RESULT")

    if (
        not selected.empty
        and {"CE", "PE"}.issubset(
            set(selected["option_type"])
        )
    ):
        print("SUCCESS: ATM CE and PE contracts selected")
    else:
        raise SystemExit(
            "FAILED: CE or PE contracts missing"
        )


if __name__ == "__main__":
    main()
