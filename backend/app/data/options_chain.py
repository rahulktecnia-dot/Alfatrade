import math
from dataclasses import dataclass
from typing import Any, Literal


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _norm_pdf(x: float) -> float:
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def black_scholes_price(
    spot: float,
    strike: float,
    t_years: float,
    rate: float,
    sigma: float,
    option_type: Literal["CE", "PE"],
) -> float:
    """Black-Scholes European option theoretical price."""
    if t_years <= 0 or sigma <= 0 or spot <= 0 or strike <= 0:
        intrinsic = max(0.0, spot - strike) if option_type == "CE" else max(0.0, strike - spot)
        return intrinsic
    sqrt_t = math.sqrt(t_years)
    d1 = (math.log(spot / strike) + (rate + 0.5 * sigma * sigma) * t_years) / (sigma * sqrt_t)
    d2 = d1 - sigma * sqrt_t
    if option_type == "CE":
        return spot * _norm_cdf(d1) - strike * math.exp(-rate * t_years) * _norm_cdf(d2)
    return strike * math.exp(-rate * t_years) * _norm_cdf(-d2) - spot * _norm_cdf(-d1)


def implied_volatility(
    market_price: float,
    spot: float,
    strike: float,
    t_years: float,
    rate: float,
    option_type: Literal["CE", "PE"],
) -> float | None:
    """Solve Black-Scholes implied volatility using Newton-Raphson with bisection fallback."""
    if market_price <= 0 or t_years <= 0 or spot <= 0 or strike <= 0:
        return None

    low, high = 0.005, 5.0
    sigma = 0.25
    for _ in range(50):
        price = black_scholes_price(spot, strike, t_years, rate, sigma, option_type)
        diff = price - market_price
        if abs(diff) < 1e-4:
            return round(sigma, 4)

        sqrt_t = math.sqrt(t_years)
        d1 = (math.log(spot / strike) + (rate + 0.5 * sigma * sigma) * t_years) / (sigma * sqrt_t)
        vega = spot * _norm_pdf(d1) * sqrt_t
        if vega > 1e-6:
            candidate = sigma - diff / vega
            if low < candidate < high:
                sigma = candidate
                continue

        if diff > 0:
            high = sigma
        else:
            low = sigma
        sigma = 0.5 * (low + high)
    return round(sigma, 4)


def option_greeks(
    spot: float,
    strike: float,
    t_years: float,
    rate: float,
    sigma: float,
    option_type: Literal["CE", "PE"],
) -> dict[str, float]:
    """Compute Delta, Gamma, Theta (per day), and Vega (per 1% IV)."""
    if t_years <= 0 or sigma <= 0 or spot <= 0 or strike <= 0:
        return {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0}

    sqrt_t = math.sqrt(t_years)
    d1 = (math.log(spot / strike) + (rate + 0.5 * sigma * sigma) * t_years) / (sigma * sqrt_t)
    d2 = d1 - sigma * sqrt_t
    pdf_d1 = _norm_pdf(d1)

    delta = _norm_cdf(d1) if option_type == "CE" else _norm_cdf(d1) - 1.0
    gamma = pdf_d1 / (spot * sigma * sqrt_t)
    vega = (spot * pdf_d1 * sqrt_t) / 100.0
    if option_type == "CE":
        theta_annual = -(spot * pdf_d1 * sigma) / (2.0 * sqrt_t) - rate * strike * math.exp(
            -rate * t_years
        ) * _norm_cdf(d2)
    else:
        theta_annual = -(spot * pdf_d1 * sigma) / (2.0 * sqrt_t) + rate * strike * math.exp(
            -rate * t_years
        ) * _norm_cdf(-d2)
    return {
        "delta": round(delta, 4),
        "gamma": round(gamma, 6),
        "theta": round(theta_annual / 365.0, 4),
        "vega": round(vega, 4),
    }


@dataclass
class OptionQuoteInput:
    strike: float
    option_type: Literal["CE", "PE"]
    ltp: float
    oi: int
    change_in_oi: int = 0
    volume: int = 0
    bid: float = 0.0
    ask: float = 0.0


def compute_max_pain(strikes: dict[float, dict[str, int]]) -> float | None:
    """Compute Max Pain strike where option buyers' aggregate intrinsic value is minimized."""
    if not strikes:
        return None
    sorted_strikes = sorted(strikes.keys())
    best_strike = sorted_strikes[0]
    min_payout = float("inf")

    for candidate in sorted_strikes:
        total_payout = 0.0
        for k, oi_map in strikes.items():
            ce_oi = oi_map.get("CE", 0)
            pe_oi = oi_map.get("PE", 0)
            if candidate > k:
                total_payout += (candidate - k) * ce_oi
            elif candidate < k:
                total_payout += (k - candidate) * pe_oi
        if total_payout < min_payout:
            min_payout = total_payout
            best_strike = candidate
    return best_strike


def build_option_chain(
    spot: float,
    t_years: float,
    quotes: list[OptionQuoteInput],
    risk_free_rate: float = 0.07,
) -> dict[str, Any]:
    """Assemble structured option chain with OI, PCR, IV, Greeks, and Max Pain."""
    by_strike: dict[float, dict[str, Any]] = {}
    oi_for_pain: dict[float, dict[str, int]] = {}
    total_ce_oi = 0
    total_pe_oi = 0
    total_ce_vol = 0
    total_pe_vol = 0

    for q in quotes:
        row = by_strike.setdefault(q.strike, {"strike": q.strike, "CE": None, "PE": None})
        pain_entry = oi_for_pain.setdefault(q.strike, {"CE": 0, "PE": 0})

        iv = implied_volatility(q.ltp, spot, q.strike, t_years, risk_free_rate, q.option_type)
        greeks = (
            option_greeks(spot, q.strike, t_years, risk_free_rate, iv, q.option_type)
            if iv is not None
            else {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0}
        )

        row[q.option_type] = {
            "ltp": q.ltp,
            "oi": q.oi,
            "change_in_oi": q.change_in_oi,
            "volume": q.volume,
            "bid": q.bid,
            "ask": q.ask,
            "iv": iv,
            "greeks": greeks,
        }
        pain_entry[q.option_type] = q.oi

        if q.option_type == "CE":
            total_ce_oi += q.oi
            total_ce_vol += q.volume
        else:
            total_pe_oi += q.oi
            total_pe_vol += q.volume

    pcr_oi = round(total_pe_oi / total_ce_oi, 4) if total_ce_oi > 0 else None
    pcr_vol = round(total_pe_vol / total_ce_vol, 4) if total_ce_vol > 0 else None
    max_pain = compute_max_pain(oi_for_pain)

    return {
        "spot": spot,
        "total_ce_oi": total_ce_oi,
        "total_pe_oi": total_pe_oi,
        "pcr_oi": pcr_oi,
        "pcr_volume": pcr_vol,
        "max_pain": max_pain,
        "chain": [by_strike[s] for s in sorted(by_strike.keys())],
    }
