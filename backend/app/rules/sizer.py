import math
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class PositionSizeResult:
    accepted: bool
    lots: int
    qty: int
    max_loss_inr: Decimal
    risk_pct: Decimal
    reason: str = ""


def compute_position_size(
    capital: Decimal,
    entry_price: Decimal,
    stop_loss: Decimal,
    lot_size: int,
    max_risk_pct: float = 1.0,
    max_alloc_pct: float = 20.0,
    max_margin_pct: float = 50.0,
    margin_used: Decimal = Decimal("0"),
    max_order_value_inr: float | None = None,
    max_lots_cap: int | None = None,
    size_multiplier: float = 1.0,
) -> PositionSizeResult:
    """
    Deterministic PositionSizer (BUILD_SPEC Section 6.5):
    Recomputes lots, qty, max_loss_inr, and risk_pct from capital and SL distance.
    """
    if capital <= 0 or entry_price <= 0 or lot_size < 1:
        return PositionSizeResult(
            accepted=False, lots=0, qty=0, max_loss_inr=Decimal("0"), risk_pct=Decimal("0"),
            reason="Invalid capital, entry price, or lot size",
        )

    risk_per_unit = abs(entry_price - stop_loss)
    if risk_per_unit <= 0:
        return PositionSizeResult(
            accepted=False, lots=0, qty=0, max_loss_inr=Decimal("0"), risk_pct=Decimal("0"),
            reason="Stop-loss must differ from entry price",
        )

    effective_risk_pct = Decimal(str(max_risk_pct)) * Decimal(str(size_multiplier))
    capital_at_risk = capital * (effective_risk_pct / Decimal("100"))
    raw_qty = math.floor(capital_at_risk / risk_per_unit)

    # Cap by per-instrument allocation (R8)
    max_alloc_val = capital * (Decimal(str(max_alloc_pct)) / Decimal("100"))
    raw_qty = min(raw_qty, math.floor(max_alloc_val / entry_price))

    # Cap by remaining margin headroom (R9)
    max_total_margin = capital * (Decimal(str(max_margin_pct)) / Decimal("100"))
    remaining_margin = max(Decimal("0"), max_total_margin - margin_used)
    raw_qty = min(raw_qty, math.floor(remaining_margin / entry_price))

    # Cap by max order value (R16)
    if max_order_value_inr is not None and max_order_value_inr > 0:
        raw_qty = min(raw_qty, math.floor(Decimal(str(max_order_value_inr)) / entry_price))

    lots = raw_qty // lot_size
    if max_lots_cap is not None and max_lots_cap > 0:
        lots = min(lots, max_lots_cap)

    if lots < 1:
        return PositionSizeResult(
            accepted=False, lots=0, qty=0, max_loss_inr=Decimal("0"), risk_pct=Decimal("0"),
            reason="Risk or capital cap too tight for 1 lot",
        )

    qty = lots * lot_size
    max_loss_inr = (risk_per_unit * Decimal(qty)).quantize(Decimal("0.01"))
    risk_pct = ((max_loss_inr / capital) * Decimal("100")).quantize(Decimal("0.001"))
    return PositionSizeResult(
        accepted=True,
        lots=lots,
        qty=qty,
        max_loss_inr=max_loss_inr,
        risk_pct=risk_pct,
    )
