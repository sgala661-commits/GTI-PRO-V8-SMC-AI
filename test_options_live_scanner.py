
from options_live_scanner import run_live_options_scan


def main():
    print("=" * 60)
    print("GTI PRO V8 - LIVE OPTIONS SCANNER TEST")
    print("=" * 60)

    result = run_live_options_scan()

    print("\nTEST RESULT:", result["signal"])

    assert result["signal"] in [
        "CALL_BUY",
        "PUT_BUY",
        "WAIT"
    ]

    assert 0 <= result["confidence"] <= 90

    print("\nPASS: Live Options Scanner Integration")
    print("No automatic orders placed.")


if __name__ == "__main__":
    main()
