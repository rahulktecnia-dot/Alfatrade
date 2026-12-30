import uuid
from decimal import Decimal

from sqlalchemy.orm import Session

from app.broker.base import Broker, OrderSpec
from app.broker.paper_broker import estimate_indian_charges, paper_broker
from app.core.audit import write_audit
from app.core.clock import utc_now
from app.models.db import Order, Proposal, Trade


async def close_paper_trade(
    db: Session,
    proposal: Proposal,
    entry_order: Order,
    exit_price: Decimal,
    exit_reason: str,
    broker: Broker | None = None,
) -> Trade:
    """Close an open paper position, model charges/R-multiple, and record Trade."""
    active_broker = broker or paper_broker
    exit_side = "SELL" if proposal.side == "BUY" else "BUY"
    exchange, tradingsymbol = (
        proposal.instrument.split(":", 1)
        if ":" in proposal.instrument
        else ("NSE", proposal.instrument)
    )
    spec = OrderSpec(
        exchange=exchange,
        tradingsymbol=tradingsymbol,
        side=exit_side,  # type: ignore[arg-type]
        qty=entry_order.qty,
        order_type="MARKET",
        product=proposal.product,  # type: ignore[arg-type]
        price=exit_price,
        tag=f"ADEXIT{str(proposal.id).replace('-', '')[:8]}",
    )
    broker_exit = await active_broker.place_order(spec)

    exit_order = Order(
        id=uuid.uuid4(),
        proposal_id=proposal.id,
        kite_order_id=broker_exit.order_id,
        tag=spec.tag,
        tradingsymbol=tradingsymbol,
        exchange=exchange,
        side=exit_side,
        qty=entry_order.qty,
        price=exit_price,
        order_type="MARKET",
        product=proposal.product,
        status=broker_exit.status,
        filled_qty=broker_exit.filled_qty,
        avg_price=broker_exit.avg_price,
        mode=entry_order.mode,
        role="EXIT",
    )
    db.add(exit_order)

    entry_px = entry_order.avg_price or proposal.entry_price
    actual_exit_px = broker_exit.avg_price or exit_price
    qty = entry_order.qty
    direction = Decimal("1") if proposal.side == "BUY" else Decimal("-1")
    gross_pnl = (actual_exit_px - entry_px) * Decimal(qty) * direction

    charges = estimate_indian_charges(entry_px * qty, proposal.side, proposal.segment) + estimate_indian_charges(
        actual_exit_px * qty, exit_side, proposal.segment
    )
    net_pnl = (gross_pnl - charges).quantize(Decimal("0.01"))

    risk_per_unit = abs(proposal.entry_price - proposal.stop_loss)
    r_mult = (
        float((actual_exit_px - entry_px) * direction / risk_per_unit)
        if risk_per_unit > 0
        else 0.0
    )

    trade = Trade(
        id=uuid.uuid4(),
        proposal_id=proposal.id,
        entry_time=entry_order.created_at or utc_now(),
        exit_time=utc_now(),
        entry_px=entry_px,
        exit_px=actual_exit_px,
        qty=qty,
        pnl=net_pnl,
        charges=charges,
        r_multiple=round(r_mult, 2),
        exit_reason=exit_reason,
        mode=entry_order.mode,
    )
    db.add(trade)
    write_audit(
        db,
        actor="system",
        action="trade.closed",
        details={
            "trade_id": str(trade.id),
            "proposal_id": str(proposal.id),
            "pnl": float(net_pnl),
            "exit_reason": exit_reason,
        },
    )
    db.commit()
    db.refresh(trade)
    return trade
