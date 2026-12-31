
from options_signal_engine import generate_options_signal


def main():
    print("=" * 50)
    print("GTI PRO V8 - OPTIONS SIGNAL ENGINE TEST")
    print("=" * 50)

    ce_quote = {
        "ltp": 120,
        "oi": 50000,
        "volume": 25000,
        "buy_quantity": 80000,
        "sell_quantity": 30000
    }

    pe_quote = {
        "ltp": 90,
        "oi": 40000,
        "volume": 18000,
        "buy_quantity": 30000,
        "sell_quantity": 70000
    }

    print("\n1. BULLISH MARKET TEST")

    bullish = generate_options_signal(
        spot_price=1300,
        spot_ema20=1280,
        spot_ema50=1260,
        ce_quote=ce_quote.copy(),
        pe_quote=pe_quote.copy(),
        pcr=1.4
    )

    print(bullish)

    assert bullish["signal"] == "CALL_BUY"
    print("PASS: CALL BUY detection")

    print("\n2. BEARISH MARKET TEST")

    bearish = generate_options_signal(
        spot_price=1200,
        spot_ema20=1220,
        spot_ema50=1240,
        ce_quote=pe_quote.copy(),
        pe_quote=ce_quote.copy(),
        pcr=0.6
    )

    print(bearish)

    assert bearish["signal"] == "PUT_BUY"
    print("PASS: PUT BUY detection")

    print("\n3. INVALID DATA TEST")

    invalid = generate_options_signal(
        spot_price=0,
        spot_ema20=1280,
        spot_ema50=1260,
        ce_quote=ce_quote.copy(),
        pe_quote=pe_quote.copy(),
        pcr=1.4
    )

    print(invalid)

    assert invalid["signal"] == "WAIT"
    print("PASS: Invalid data protection")

    print("\nSUCCESS: ALL OPTIONS SIGNAL TESTS PASSED")


if __name__ == "__main__":
    main()
