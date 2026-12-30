import uuid
from decimal import Decimal

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.broker.base import Broker, OrderSpec
from app.broker.paper_broker import paper_broker
from app.core.audit import write_audit
from app.core.config import Settings, get_settings
from app.models.db import Order, Proposal, RuleEvaluation
from app.orchestrator.state import get_system_state


class ExecutionGuardError(Exception):
    """Raised when ExecutionService.place_order() refuses execution."""


class ExecutionService:
    """
    Single source of truth for order placement (BUILD_SPEC Section 1 Rule 2 & Section 6.4).
    No other module may send an order to a broker.
    """

    @staticmethod
    async def place_order(
        db: Session,
        proposal_id: uuid.UUID,
        broker: Broker | None = None,
        settings: Settings | None = None,
        approved_by_user: bool = False,
        actor: str = "system",
    ) -> Order:
        cfg = settings or get_settings()

        proposal = db.get(Proposal, proposal_id)
        if proposal is None:
            raise ExecutionGuardError(f"Proposal {proposal_id} not found")

        # Hard refusal unless a stored PASS rule evaluation exists
        evaluation = db.scalar(
            select(RuleEvaluation)
            .where(RuleEvaluation.proposal_id == proposal_id)
            .order_by(desc(RuleEvaluation.evaluated_at))
            .limit(1)
        )
        if evaluation is None or evaluation.result != "PASS":
            raise ExecutionGuardError(
                f"Refused: no PASS rule_evaluation for proposal {proposal_id}"
            )

        # System must be OK (not LOCKED or KILLED)
        state = get_system_state(db)
        if state.status != "OK":
            raise ExecutionGuardError(f"Refused: system state is {state.status} ({state.reason})")

        # Mode & Auto gate
        if cfg.mode == "approval" and not approved_by_user:
            raise ExecutionGuardError("Refused: approval mode requires explicit user approval")
        if cfg.mode == "auto" and not cfg.auto_mode_enabled:
            raise ExecutionGuardError("Refused: AUTO_MODE_ENABLED is false")

        # Idempotency: return existing ENTRY order if already placed
        existing = db.scalar(
            select(Order).where(Order.proposal_id == proposal_id, Order.role == "ENTRY")
        )
        if existing is not None:
            return existing

        # Support PaperBroker in paper mode, or injected KiteBroker in approval/auto mode
        if cfg.mode == "paper":
            active_broker = broker or paper_broker
        else:
            if broker is None:
                raise ExecutionGuardError("Live KiteBroker instance required for live/approval mode")
            active_broker = broker
        exchange, tradingsymbol = (
            proposal.instrument.split(":", 1)
            if ":" in proposal.instrument
            else ("NSE", proposal.instrument)
        )
        tag = f"AD{str(proposal.id).replace('-', '')[:12]}"
        spec = OrderSpec(
            exchange=exchange,
            tradingsymbol=tradingsymbol,
            side=proposal.side,  # type: ignore[arg-type]
            qty=proposal.qty,
            order_type=proposal.order_type,  # type: ignore[arg-type]
            product=proposal.product,  # type: ignore[arg-type]
            price=Decimal(proposal.entry_price),
            tag=tag,
        )

        broker_order = await active_broker.place_order(spec)

        db_order = Order(
            id=uuid.uuid4(),
            proposal_id=proposal.id,
            kite_order_id=broker_order.order_id,
            tag=tag,
            tradingsymbol=tradingsymbol,
            exchange=exchange,
            side=proposal.side,
            qty=proposal.qty,
            price=proposal.entry_price,
            order_type=proposal.order_type,
            product=proposal.product,
            status=broker_order.status,
            filled_qty=broker_order.filled_qty,
            avg_price=broker_order.avg_price,
            rejection_reason=broker_order.rejection_reason,
            mode=cfg.mode,
            role="ENTRY",
        )
        db.add(db_order)
        proposal.status = "EXECUTED"

        write_audit(
            db,
            actor=actor,
            action="order.placed",
            details={
                "proposal_id": str(proposal.id),
                "order_id": str(db_order.id),
                "kite_order_id": broker_order.order_id,
                "mode": cfg.mode,
            },
        )
        db.commit()
        db.refresh(db_order)
        return db_order
