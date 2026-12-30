import uuid
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from app.broker.base import OrderSpec
from app.broker.execution_service import ExecutionGuardError, ExecutionService
from app.broker.order_monitor import close_paper_trade
from app.broker.paper_broker import PaperBroker
from app.core.clock import IST, utc_now
from app.core.config import Settings
from app.journal.postmortem import create_trade_postmortem
from app.models.db import Proposal
from app.models.schemas import Instrument, TradePlan
from app.orchestrator.state import get_system_state
from app.rules.context import RuleContext
from app.rules.engine import evaluate
from app.rules.killswitch import trigger_kill_switch


def _seed_proposal(db: Session) -> tuple[Proposal, TradePlan]:
    pid = uuid.uuid4()
    valid_until = utc_now() + timedelta(minutes=30)
    plan = TradePlan(
        proposal_id=pid,
        instrument=Instrument(exchange="NSE", tradingsymbol="RELIANCE", segment="EQ", lot_size=1),
        side="BUY",
        product="MIS",
        entry_price=Decimal("2500.00"),
        stop_loss=Decimal("2475.00"),
        targets=[Decimal("2550.00")],
        quantity_lots=10,
        confidence=0.8,
        rationale="Breakout",
        valid_until=valid_until,
        agent_votes={"technical": "BULLISH"},
    )
    row = Proposal(
        id=pid,
        instrument="NSE:RELIANCE",
        segment="EQ",
        side="BUY",
        product="MIS",
        order_type="LIMIT",
        entry_price=plan.entry_price,
        stop_loss=plan.stop_loss,
        targets=[2550.0],
        qty=10,
        lots=10,
        max_loss_inr=Decimal("250.00"),
        risk_pct=Decimal("0.050"),
        risk_reward=Decimal("2.00"),
        confidence=0.8,
        status="PENDING",
        mode="paper",
        valid_until=valid_until,
    )
    db.add(row)
    db.commit()
    return row, plan


async def test_execution_refuses_without_pass_evaluation(
    db_session: Session,
    test_settings: Settings,
) -> None:
    proposal, _ = _seed_proposal(db_session)
    broker = PaperBroker()

    with pytest.raises(ExecutionGuardError, match="PASS"):
        await ExecutionService.place_order(
            db=db_session,
            proposal_id=proposal.id,
            broker=broker,
            settings=test_settings,
        )


async def test_full_paper_trade_flow_and_idempotency(
    db_session: Session,
    test_settings: Settings,
) -> None:
    proposal, plan = _seed_proposal(db_session)
    ctx = RuleContext(
        capital=Decimal("500000"),
        proposed_qty=10,
        proposed_risk_pct=0.05,
        now_ist=datetime(2026, 12, 8, 10, 0, tzinfo=IST),
    )
    eval_res = evaluate(plan, ctx, db=db_session)
    assert eval_res.result == "PASS"

    broker = PaperBroker()
    order1 = await ExecutionService.place_order(
        db=db_session,
        proposal_id=proposal.id,
        broker=broker,
        settings=test_settings,
    )
    assert order1.status == "COMPLETE"
    assert order1.mode == "paper"

    # Idempotency: second call returns the same ENTRY order without duplicating
    order2 = await ExecutionService.place_order(
        db=db_session,
        proposal_id=proposal.id,
        broker=broker,
        settings=test_settings,
    )
    assert order2.id == order1.id
    assert len(await broker.orders()) == 1

    # Close trade at target and generate journal post-mortem
    trade = await close_paper_trade(
        db=db_session,
        proposal=proposal,
        entry_order=order1,
        exit_price=Decimal("2550.00"),
        exit_reason="TARGET_HIT",
        broker=broker,
    )
    assert trade.pnl is not None and trade.pnl > 0
    journal = create_trade_postmortem(db=db_session, trade=trade, proposal=proposal)
    assert journal.plan_adherence == 1.0


async def test_kill_switch_cancels_pending_orders_and_locks_system(
    db_session: Session,
) -> None:
    proposal, _ = _seed_proposal(db_session)
    broker = PaperBroker()
    pending_sl = await broker.place_order(
        OrderSpec(
            exchange="NSE",
            tradingsymbol="RELIANCE",
            side="SELL",
            qty=10,
            order_type="SL-M",
            product="MIS",
            trigger_price=Decimal("2475.00"),
        )
    )
    assert pending_sl.status == "TRIGGER PENDING"

    res = await trigger_kill_switch(db=db_session, broker=broker, reason="Daily loss drill")
    assert res["status"] == "KILLED"
    assert pending_sl.order_id in res["cancelled_orders"]
    assert get_system_state(db_session).status == "KILLED"

    db_session.refresh(proposal)
    assert proposal.status == "EXPIRED"
