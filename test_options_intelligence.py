
from options_intelligence import (
    calculate_pcr,
    calculate_oi_change,
    interpret_pcr,
    build_options_report
)


def main():
    print("=" * 50)
    print("GTI PRO V8 - OPTIONS INTELLIGENCE TEST")
    print("=" * 50)

    current_quotes = [
        {"symbol": "TEST100CE", "option_type": "CE", "oi": 10000},
        {"symbol": "TEST100PE", "option_type": "PE", "oi": 15000},
        {"symbol": "TEST200CE", "option_type": "CE", "oi": 20000},
        {"symbol": "TEST200PE", "option_type": "PE", "oi": 25000}
    ]

    previous_quotes = [
        {"symbol": "TEST100CE", "oi": 8000},
        {"symbol": "TEST100PE", "oi": 12000},
        {"symbol": "TEST200CE", "oi": 18000},
        {"symbol": "TEST200PE", "oi": 20000}
    ]

    print("\n1. PCR TEST")

    pcr_data = calculate_pcr(current_quotes)

    print("Total CE OI:", pcr_data["ce_oi"])
    print("Total PE OI:", pcr_data["pe_oi"])
    print("PCR:", pcr_data["pcr"])

    assert pcr_data["ce_oi"] == 30000
    assert pcr_data["pe_oi"] == 40000
    assert pcr_data["pcr"] == 1.333

    print("PASS: PCR calculation")

    print("\n2. OI CHANGE TEST")

    changes = calculate_oi_change(
        current_quotes,
        previous_quotes
    )

    print(changes.to_string(index=False))

    assert len(changes) == 4
    assert changes["oi_change"].sum() == 12000

    print("PASS: OI Change calculation")

    print("\n3. MARKET BIAS TEST")

    bias = interpret_pcr(pcr_data["pcr"])

    print("Market Bias:", bias)

    assert bias == "BULLISH_BIAS"

    print("PASS: Market Bias")

    print("\n4. COMPLETE REPORT TEST")

    report = build_options_report(
        current_quotes,
        previous_quotes
    )

    print("PCR:", report["pcr"])
    print("Market Bias:", report["market_bias"])
    print("OI Change Records:", len(report["oi_change"]))

    assert len(report["oi_change"]) == 4

    print("\nSUCCESS: ALL OPTIONS INTELLIGENCE TESTS PASSED")


if __name__ == "__main__":
    main()
