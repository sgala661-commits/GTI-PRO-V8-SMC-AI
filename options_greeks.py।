
import math
from datetime import datetime, date, time
from zoneinfo import ZoneInfo


IST = ZoneInfo("Asia/Kolkata")

# Assumptions used for theoretical calculations
DEFAULT_RISK_FREE_RATE = 0.065
DEFAULT_DIVIDEND_YIELD = 0.0


def normal_cdf(value):
    return 0.5 * (1.0 + math.erf(value / math.sqrt(2.0)))


def normal_pdf(value):
    return math.exp(-0.5 * value * value) / math.sqrt(2.0 * math.pi)


def expiry_datetime(expiry):
    """
    NSE expiry is treated as 15:30 IST on the expiry date.
    """

    if isinstance(expiry, datetime):
        if expiry.tzinfo is None:
            return expiry.replace(tzinfo=IST)
        return expiry.astimezone(IST)

    if isinstance(expiry, date):
        expiry_date = expiry
    else:
        expiry_date = datetime.strptime(
            str(expiry)[:10], "%Y-%m-%d"
        ).date()

    return datetime.combine(
        expiry_date,
        time(15, 30),
        tzinfo=IST
    )


def black_scholes_price(
    spot,
    strike,
    time_years,
    volatility,
    risk_free_rate,
    dividend_yield,
    option_type
):
    if time_years <= 0 or volatility <= 0:
        return 0.0

    sqrt_t = math.sqrt(time_years)

    d1 = (
        math.log(spot / strike)
        + (
            risk_free_rate
            - dividend_yield
            + 0.5 * volatility * volatility
        ) * time_years
    ) / (volatility * sqrt_t)

    d2 = d1 - volatility * sqrt_t

    discount_r = math.exp(-risk_free_rate * time_years)
    discount_q = math.exp(-dividend_yield * time_years)

    if option_type == "CE":
        return (
            spot * discount_q * normal_cdf(d1)
            - strike * discount_r * normal_cdf(d2)
        )

    return (
        strike * discount_r * normal_cdf(-d2)
        - spot * discount_q * normal_cdf(-d1)
    )


def calculate_implied_volatility(
    premium,
    spot,
    strike,
    time_years,
    risk_free_rate,
    dividend_yield,
    option_type
):
    """
    Calculates IV using bisection.
    Returns decimal volatility, e.g. 0.20 = 20%.
    """

    if premium <= 0 or time_years <= 0:
        return None

    discount_r = math.exp(-risk_free_rate * time_years)
    discount_q = math.exp(-dividend_yield * time_years)

    if option_type == "CE":
        intrinsic = max(
            spot * discount_q - strike * discount_r, 0
        )
    else:
        intrinsic = max(
            strike * discount_r - spot * discount_q, 0
        )

    if premium < intrinsic - 0.01:
        return None

    low = 0.0001
    high = 5.0

    high_price = black_scholes_price(
        spot, strike, time_years, high,
        risk_free_rate, dividend_yield, option_type
    )

    if premium > high_price:
        return None

    for _ in range(100):
        mid = (low + high) / 2.0

        theoretical = black_scholes_price(
            spot, strike, time_years, mid,
            risk_free_rate, dividend_yield, option_type
        )

        if theoretical > premium:
            high = mid
        else:
            low = mid

    return (low + high) / 2.0


def calculate_option_greeks(
    spot,
    strike,
    premium,
    expiry,
    option_type,
    risk_free_rate=DEFAULT_RISK_FREE_RATE,
    dividend_yield=DEFAULT_DIVIDEND_YIELD
):
    """
    Returns theoretical Black-Scholes Greeks.

    Delta:
        Change in option value for 1 point spot change.

    Gamma:
        Change in delta for 1 point spot change.

    Theta:
        Approximate time decay per calendar day.

    Vega:
        Change in option value for 1 percentage-point IV change.

    IV:
        Implied volatility in percentage.
    """

    result = {
        "status": "unavailable",
        "option_type": str(option_type).upper(),
        "iv": None,
        "delta": None,
        "gamma": None,
        "theta_per_day": None,
        "vega_per_1pct": None,
        "model": "Black-Scholes",
        "risk_free_rate_pct": round(
            risk_free_rate * 100, 2
        ),
        "dividend_yield_pct": round(
            dividend_yield * 100, 2
        ),
        "warnings": []
    }

    try:
        spot = float(spot)
        strike = float(strike)
        premium = float(premium)
        risk_free_rate = float(risk_free_rate)
        dividend_yield = float(dividend_yield)
        option_type = str(option_type).upper()

        if option_type not in ("CE", "PE"):
            raise ValueError("Option type must be CE or PE")

        if min(spot, strike, premium) <= 0:
            raise ValueError("Spot, strike and premium must be positive")

        if risk_free_rate < 0 or dividend_yield < 0:
            raise ValueError("Rates cannot be negative")

        expiry = expiry_datetime(expiry)
        now = datetime.now(IST)

        seconds_left = (expiry - now).total_seconds()

        if seconds_left <= 0:
            result["warnings"].append("Option expiry has passed")
            return result

        time_years = seconds_left / (365.0 * 24 * 60 * 60)

        iv = calculate_implied_volatility(
            premium,
            spot,
            strike,
            time_years,
            risk_free_rate,
            dividend_yield,
            option_type
        )

        if iv is None:
            result["warnings"].append(
                "IV unavailable: premium may be invalid or inconsistent"
            )
            return result

        sqrt_t = math.sqrt(time_years)

        d1 = (
            math.log(spot / strike)
            + (
                risk_free_rate
                - dividend_yield
                + 0.5 * iv * iv
            ) * time_years
        ) / (iv * sqrt_t)

        d2 = d1 - iv * sqrt_t

        discount_q = math.exp(-dividend_yield * time_years)
        discount_r = math.exp(-risk_free_rate * time_years)

        pdf_d1 = normal_pdf(d1)

        gamma = (
            discount_q * pdf_d1
            / (spot * iv * sqrt_t)
        )

        vega = (
            spot * discount_q * pdf_d1 * sqrt_t
        ) / 100.0

        common_theta = (
            -spot * discount_q * pdf_d1 * iv
            / (2.0 * sqrt_t)
        )

        if option_type == "CE":
            delta = discount_q * normal_cdf(d1)

            theta = (
                common_theta
                - risk_free_rate * strike * discount_r
                * normal_cdf(d2)
                + dividend_yield * spot * discount_q
                * normal_cdf(d1)
            )

        else:
            delta = -discount_q * normal_cdf(-d1)

            theta = (
                common_theta
                + risk_free_rate * strike * discount_r
                * normal_cdf(-d2)
                - dividend_yield * spot * discount_q
                * normal_cdf(-d1)
            )

        result.update({
            "status": "success",
            "iv": round(iv * 100, 2),
            "delta": round(delta, 4),
            "gamma": round(gamma, 6),
            "theta_per_day": round(theta / 365.0, 4),
            "vega_per_1pct": round(vega, 4),
            "time_to_expiry_days": round(
                time_years * 365.0, 3
            )
        })

        result["warnings"].append(
            "Theoretical Greeks; not exchange-provided values"
        )

        return result

    except (TypeError, ValueError, OverflowError) as error:
        result["warnings"].append(str(error))
        return result
