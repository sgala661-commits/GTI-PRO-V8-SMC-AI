
from scanner import run_cash_scan


def main():
    print("=" * 50)
    print("GTI PRO V8 - CASH SCANNER INTEGRATION TEST")
    print("=" * 50)

    result = run_cash_scan(
        limit=2,
        timeframe="5M"
    )

    print("Status:", result.get("status"))
    print("Scanned:", result.get("scanned"))
    print("Failed:", result.get("failed"))
    print("BUY:", result.get("buy_count"))
    print("SELL:", result.get("sell_count"))
    print("WAIT:", result.get("wait_count"))

    for item in result.get("results", []):
        print("-" * 40)
        print("Symbol:", item["symbol"])
        print("Signal:", item["signal"])
        print("Price:", item["price"])
        print("Entry:", item["entry"])
        print("Stop Loss:", item["stop_loss"])
        print("Target:", item["target"])

    for error in result.get("errors", []):
        print("SCAN ERROR:", error)

    if result.get("status") != "success":
        raise RuntimeError("Cash scanner test failed")

    if result.get("scanned", 0) == 0:
        raise RuntimeError("No stock was scanned")

    print("CASH SCANNER TEST PASSED")


if __name__ == "__main__":
    main()
