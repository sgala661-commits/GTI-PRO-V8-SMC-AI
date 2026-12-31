
from universe import get_universe


def main():
    print("=" * 45)
    print("GTI PRO V8 - UNIVERSE TEST")
    print("=" * 45)

    universe = get_universe()

    cash = universe["cash"]
    fo = universe["fo"]

    print("\nCASH EQUITY")
    print("Total stocks:", len(cash))
    print(cash.head(10).to_string(index=False))

    print("\nF&O FUTURES CONTRACTS")
    print("Total contracts:", len(fo))
    print(fo.head(10).to_string(index=False))

    print("\nTEST RESULT")

    if len(cash) > 0 and len(fo) > 0:
        print("SUCCESS: Cash and F&O data received")
    else:
        print("FAILED: One or both lists are empty")


if __name__ == "__main__":
    main()
