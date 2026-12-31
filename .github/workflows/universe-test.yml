
from universe import get_universe


def main():
    print("=" * 50)
    print("GTI PRO V8 - COMPLETE UNIVERSE TEST")
    print("=" * 50)

    universe = get_universe()

    cash = universe["cash"]
    futures = universe["fo"]
    options = universe["options"]

    print("\nCASH EQUITY")
    print("Total stocks:", len(cash))
    print(cash.head(5).to_string(index=False))

    print("\nF&O FUTURES")
    print("Total contracts:", len(futures))
    print(futures.head(5).to_string(index=False))

    print("\nF&O OPTIONS")
    print("Total contracts:", len(options))
    print(options.head(10).to_string(index=False))

    print("\nOPTIONS CE / PE SUMMARY")

    if len(options) > 0:
        print(options["option_type"].value_counts().to_string())
    else:
        print("No Options contracts found")

    print("\nTEST RESULT")

    if len(cash) > 0 and len(futures) > 0 and len(options) > 0:
        print("SUCCESS: Cash, Futures and Options data received")
    else:
        print("FAILED: One or more instrument lists are empty")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
