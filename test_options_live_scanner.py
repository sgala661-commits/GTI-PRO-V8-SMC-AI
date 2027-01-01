
from options_live_scanner import run_live_options_scan


def main():
    print("=" * 60)
    print("GTI PRO V8 - MULTI STOCK OPTIONS TEST")
    print("=" * 60)

    result = run_live_options_scan(batch=0)

    assert result["status"] == "success"
    assert isinstance(result["results"], list)
    assert result["automatic_orders"] is False

    print("\nStocks scanned:", result["scanned_stocks"])
    print("Total F&O stocks:", result["total_stocks"])
    print("Candidates:", result["candidate_count"])
    print("Options analysed:", len(result["results"]))
    print("Next batch:", result["next_batch"])

    for item in result["results"]:
        print("\n" + "-" * 40)
        print("Stock:", item.get("underlying"))
        print("F&O Signal:", item.get("fo_signal"))
        print("Option Signal:", item.get("signal"))
        print("Confidence:", item.get("confidence"))
        print("Spot Price:", item.get("spot_price"))
        print("Expiry:", item.get("expiry"))
        print("ATM Strike:", item.get("atm_strike"))
        print("PCR:", item.get("pcr"))

        assert item.get("signal") in [
            "CALL_BUY",
            "PUT_BUY",
            "WAIT"
        ]

        assert 0 <= item.get("confidence", 0) <= 100

    for error in result.get("errors", []):
        print("Options Error:", error)

    for error in result.get("fo_errors", []):
        print("F&O Error:", error)

    print("\nPASS: Multi Stock Scanner Structure")
    print("No automatic orders placed.")


if __name__ == "__main__":
    main()
