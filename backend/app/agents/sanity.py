from decimal import Decimal

from app.data.instruments import InstrumentStore
from app.models.schemas import TradePlan


class SanityValidationError(ValueError):
    """Raised when an LLM-proposed TradePlan fails deterministic sanity checks."""


def sanitize_and_validate(
    plan: TradePlan,
    store: InstrumentStore | None = None,
    day_low: float | None = None,
    day_high: float | None = None,
) -> tuple[TradePlan, Decimal]:
    """
    Validate LLM TradePlan against market reality (BUILD_SPEC Section 8):
    - Instrument exists in master (if store loaded)
    - Lot size matches master
    - Stop-loss is on the correct side of entry
    - Targets are non-empty and on the profit side of entry
    - Price levels fall within [day_low * 0.97, day_high * 1.03] when supplied
    - Recompute R:R deterministically
    """
    if plan.entry_price <= 0 or plan.stop_loss <= 0:
        raise SanityValidationError("Entry price and stop_loss must be positive")

    if not plan.targets:
        raise SanityValidationError("At least one target is required")

    if plan.side == "BUY":
        if plan.stop_loss >= plan.entry_price:
            raise SanityValidationError("BUY trade must have stop_loss < entry_price")
        if any(t <= plan.entry_price for t in plan.targets):
            raise SanityValidationError("BUY trade targets must be > entry_price")
    else:
        if plan.stop_loss <= plan.entry_price:
            raise SanityValidationError("SELL trade must have stop_loss > entry_price")
        if any(t >= plan.entry_price for t in plan.targets):
            raise SanityValidationError("SELL trade targets must be < entry_price")

    if store is not None:
        info = store.get_by_symbol(plan.instrument.exchange, plan.instrument.tradingsymbol)
        if info is not None:
            plan = plan.model_copy(
                update={
                    "instrument": plan.instrument.model_copy(
                        update={"lot_size": info.lot_size}
                    )
                }
            )

    if day_low is not None and day_high is not None and day_low > 0 and day_high >= day_low:
        low_bound = Decimal(str(day_low * 0.97))
        high_bound = Decimal(str(day_high * 1.03))
        for label, level in [("entry_price", plan.entry_price), ("stop_loss", plan.stop_loss)]:
            if not (low_bound <= level <= high_bound):
                raise SanityValidationError(
                    f"{label}={level} outside plausible range [{low_bound:.2f}, {high_bound:.2f}]"
                )

    risk = abs(plan.entry_price - plan.stop_loss)
    reward = abs(plan.targets[0] - plan.entry_price)
    rr = (reward / risk).quantize(Decimal("0.01")) if risk > 0 else Decimal("0.00")
    return plan, rr
