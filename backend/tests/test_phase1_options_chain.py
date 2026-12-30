from app.data.options_chain import (
    OptionQuoteInput,
    black_scholes_price,
    build_option_chain,
    implied_volatility,
)


def test_implied_volatility_recovers_sigma() -> None:
    spot = 24500.0
    strike = 24500.0
    t_years = 7.0 / 365.0
    rate = 0.07
    true_sigma = 0.18

    price = black_scholes_price(spot, strike, t_years, rate, true_sigma, "CE")
    solved_iv = implied_volatility(price, spot, strike, t_years, rate, "CE")
    assert solved_iv is not None
    assert abs(solved_iv - true_sigma) < 0.005


def test_option_chain_pcr_and_max_pain() -> None:
    spot = 24500.0
    t_years = 5.0 / 365.0
    quotes = [
        OptionQuoteInput(strike=24400, option_type="CE", ltp=185.0, oi=100_000, volume=20_000),
        OptionQuoteInput(strike=24400, option_type="PE", ltp=55.0, oi=250_000, volume=30_000),
        OptionQuoteInput(strike=24500, option_type="CE", ltp=115.0, oi=300_000, volume=50_000),
        OptionQuoteInput(strike=24500, option_type="PE", ltp=95.0, oi=350_000, volume=45_000),
        OptionQuoteInput(strike=24600, option_type="CE", ltp=60.0, oi=400_000, volume=60_000),
        OptionQuoteInput(strike=24600, option_type="PE", ltp=155.0, oi=120_000, volume=15_000),
    ]
    chain = build_option_chain(spot=spot, t_years=t_years, quotes=quotes)

    assert chain["total_ce_oi"] == 800_000
    assert chain["total_pe_oi"] == 720_000
    assert chain["pcr_oi"] == 0.9
    assert chain["max_pain"] == 24500.0
    assert len(chain["chain"]) == 3
    assert chain["chain"][1]["CE"]["iv"] is not None
    assert -1.0 <= chain["chain"][1]["PE"]["greeks"]["delta"] <= 0.0
