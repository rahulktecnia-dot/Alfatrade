from typing import Any

from app.models.db import Trade


def compute_performance(
    trades: list[Trade],
    starting_capital: float = 500_000.0,
) -> dict[str, Any]:
    """Compute trading performance metrics and equity curve from closed trades."""
    if not trades:
        return {
            "total_trades": 0,
            "wins": 0,
            "losses": 0,
            "win_rate": 0.0,
            "net_pnl": 0.0,
            "gross_profit": 0.0,
            "gross_loss": 0.0,
            "profit_factor": 0.0,
            "avg_r_multiple": 0.0,
            "expectancy_r": 0.0,
            "max_drawdown_inr": 0.0,
            "max_drawdown_pct": 0.0,
            "r_distribution": [],
            "equity_curve": [{"index": 0, "equity": starting_capital, "pnl": 0.0}],
        }

    pnls = [float(t.pnl or 0.0) for t in trades]
    r_vals = [float(t.r_multiple or 0.0) for t in trades]
    wins = sum(1 for p in pnls if p > 0)
    losses = sum(1 for p in pnls if p <= 0)
    gross_profit = sum(p for p in pnls if p > 0)
    gross_loss = abs(sum(p for p in pnls if p < 0))
    net_pnl = sum(pnls)

    profit_factor = (
        round(gross_profit / gross_loss, 2)
        if gross_loss > 0
        else (999.0 if gross_profit > 0 else 0.0)
    )

    equity = starting_capital
    peak = starting_capital
    max_dd_inr = 0.0
    max_dd_pct = 0.0
    curve = [{"index": 0, "equity": round(equity, 2), "pnl": 0.0}]

    for idx, p in enumerate(pnls, start=1):
        equity += p
        peak = max(peak, equity)
        dd = peak - equity
        if dd > max_dd_inr:
            max_dd_inr = dd
            max_dd_pct = (dd / peak * 100.0) if peak > 0 else 0.0
        curve.append({"index": idx, "equity": round(equity, 2), "pnl": round(p, 2)})

    avg_r = sum(r_vals) / len(r_vals)
    return {
        "total_trades": len(trades),
        "wins": wins,
        "losses": losses,
        "win_rate": round(wins / len(trades) * 100.0, 2),
        "net_pnl": round(net_pnl, 2),
        "gross_profit": round(gross_profit, 2),
        "gross_loss": round(gross_loss, 2),
        "profit_factor": profit_factor,
        "avg_r_multiple": round(avg_r, 3),
        "expectancy_r": round(avg_r, 3),
        "max_drawdown_inr": round(max_dd_inr, 2),
        "max_drawdown_pct": round(max_dd_pct, 2),
        "r_distribution": r_vals,
        "equity_curve": curve,
    }
