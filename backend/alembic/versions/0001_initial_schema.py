"""Initial schema and rule_config seed

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-08 00:00:00
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONB = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")
TEXT_ARRAY = sa.JSON().with_variant(postgresql.ARRAY(sa.Text()), "postgresql")

RULE_SEEDS = [
    ("R1", {"key": "max_risk_per_trade_pct", "value": 1.0}),
    ("R2", {"key": "daily_max_loss_pct", "value": 2.0}),
    ("R3", {"key": "weekly_max_loss_pct", "value": 5.0}),
    ("R4", {"key": "max_open_positions", "value": 3}),
    ("R5", {"key": "max_trades_per_day", "value": 4}),
    ("R6", {"key": "stop_loss_mandatory", "value": True}),
    ("R7", {"key": "min_risk_reward", "value": 1.5}),
    ("R8", {"key": "max_alloc_per_instrument_pct", "value": 20.0}),
    ("R9", {"key": "max_margin_utilisation_pct", "value": 50.0}),
    ("R10", {"key": "allowed_instruments", "value": ["NIFTY", "BANKNIFTY"]}),
    ("R11", {"key": "liquidity", "value": {"min_volume": 10000, "max_spread_pct": 0.5, "min_oi": 50000}}),
    ("R12", {"key": "no_naked_option_selling", "value": True}),
    ("R13", {"key": "options_expiry_day_cutoff", "value": "13:30"}),
    ("R14", {"key": "max_quote_age_sec", "value": 3}),
    ("R15", {"key": "max_price_drift_pct", "value": 0.3}),
    ("R16", {"key": "max_order_limits", "value": {"max_order_value_inr": 200000, "max_lots": 2}}),
    ("R17", {"key": "max_orders_per_minute", "value": 5}),
    ("P1", {"key": "cooldown_after_loss_min", "value": 30}),
    ("P2", {"key": "max_consecutive_losses", "value": 2}),
    ("P3", {"key": "revenge_trade_detector", "value": True}),
    ("P4", {"key": "overtrading_detector", "value": True}),
    ("P5", {"key": "fomo_detector", "value": True}),
    ("P6", {"key": "no_averaging_down", "value": True}),
    ("P7", {"key": "no_widening_stop", "value": True}),
    ("P8", {"key": "plan_adherence_reason_required", "value": True}),
    ("P9", {"key": "trading_windows", "value": [["09:25", "11:30"], ["13:30", "15:00"]]}),
    ("P10", {"key": "premarket_checklist_required", "value": True}),
    ("P11", {"key": "post_big_win_caution", "value": {"threshold_pct": 3.0, "size_factor": 0.5}}),
    ("P12", {"key": "eod_review_required", "value": False}),
    ("SYS_CUTOFF", {"key": "new_entry_cutoff", "value": "15:00"}),
    ("SYS_SQUAREOFF", {"key": "mis_squareoff", "value": "15:15"}),
    ("SYS_LOOSEN_DELAY", {"key": "loosening_delay_hours", "value": 24}),
]


def upgrade() -> None:
    op.create_table(
        "settings",
        sa.Column("key", sa.Text(), primary_key=True),
        sa.Column("value", JSONB, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "provider_keys",
        sa.Column("provider", sa.Text(), primary_key=True),
        sa.Column("encrypted_key", sa.LargeBinary(), nullable=False),
        sa.Column("default_model", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), server_default="untested"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "kite_session",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Text(), nullable=True),
        sa.Column("access_token_enc", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "watchlist",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("exchange", sa.Text(), nullable=False),
        sa.Column("tradingsymbol", sa.Text(), nullable=False),
        sa.Column("instrument_token", sa.BigInteger(), nullable=True),
        sa.Column("segment", sa.Text(), nullable=True),
        sa.Column("active", sa.Boolean(), server_default=sa.true()),
        sa.UniqueConstraint("exchange", "tradingsymbol", name="uq_watchlist_symbol"),
    )
    op.create_table(
        "agent_config",
        sa.Column("agent_name", sa.Text(), primary_key=True),
        sa.Column("provider", sa.Text(), nullable=True),
        sa.Column("model", sa.Text(), nullable=True),
        sa.Column("temperature", sa.Float(), server_default="0.2"),
        sa.Column("enabled", sa.Boolean(), server_default=sa.true()),
        sa.Column("prompt_version", sa.Text(), server_default="v1"),
    )
    op.create_table(
        "agent_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("run_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("proposal_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("agent_name", sa.Text(), nullable=False),
        sa.Column("input_hash", sa.Text(), nullable=True),
        sa.Column("prompt_version", sa.Text(), nullable=True),
        sa.Column("model", sa.Text(), nullable=True),
        sa.Column("output_json", JSONB, nullable=True),
        sa.Column("tokens_in", sa.Integer(), nullable=True),
        sa.Column("tokens_out", sa.Integer(), nullable=True),
        sa.Column("cost_inr", sa.Numeric(10, 4), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("status", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "proposals",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("instrument", sa.Text(), nullable=False),
        sa.Column("segment", sa.Text(), nullable=False),
        sa.Column("side", sa.Text(), nullable=False),
        sa.Column("product", sa.Text(), nullable=False),
        sa.Column("order_type", sa.Text(), nullable=False),
        sa.Column("entry_price", sa.Numeric(14, 2), nullable=False),
        sa.Column("stop_loss", sa.Numeric(14, 2), nullable=False),
        sa.Column("targets", JSONB, nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("lots", sa.Integer(), nullable=False),
        sa.Column("max_loss_inr", sa.Numeric(14, 2), nullable=False),
        sa.Column("risk_pct", sa.Numeric(6, 3), nullable=False),
        sa.Column("risk_reward", sa.Numeric(6, 2), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("mode", sa.Text(), nullable=False),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("plan_json", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "rule_evaluations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("proposal_id", sa.Uuid(as_uuid=True), sa.ForeignKey("proposals.id"), nullable=False),
        sa.Column("result", sa.Text(), nullable=False),
        sa.Column("checks", JSONB, nullable=False),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "orders",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("proposal_id", sa.Uuid(as_uuid=True), sa.ForeignKey("proposals.id"), nullable=False),
        sa.Column("kite_order_id", sa.Text(), nullable=True),
        sa.Column("tag", sa.Text(), nullable=True),
        sa.Column("tradingsymbol", sa.Text(), nullable=False),
        sa.Column("exchange", sa.Text(), nullable=False),
        sa.Column("side", sa.Text(), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(14, 2), nullable=True),
        sa.Column("order_type", sa.Text(), nullable=False),
        sa.Column("product", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("filled_qty", sa.Integer(), server_default="0"),
        sa.Column("avg_price", sa.Numeric(14, 2), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("mode", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("proposal_id", "role", name="uq_orders_proposal_entry"),
    )
    op.create_table(
        "trades",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("proposal_id", sa.Uuid(as_uuid=True), sa.ForeignKey("proposals.id"), nullable=False),
        sa.Column("entry_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("exit_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("entry_px", sa.Numeric(14, 2), nullable=True),
        sa.Column("exit_px", sa.Numeric(14, 2), nullable=True),
        sa.Column("qty", sa.Integer(), nullable=True),
        sa.Column("pnl", sa.Numeric(14, 2), nullable=True),
        sa.Column("charges", sa.Numeric(14, 2), nullable=True),
        sa.Column("r_multiple", sa.Float(), nullable=True),
        sa.Column("exit_reason", sa.Text(), nullable=True),
        sa.Column("mode", sa.Text(), nullable=True),
    )
    op.create_table(
        "journal_entries",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("trade_id", sa.Uuid(as_uuid=True), sa.ForeignKey("trades.id"), nullable=False),
        sa.Column("ai_postmortem", JSONB, nullable=True),
        sa.Column("user_notes", sa.Text(), nullable=True),
        sa.Column("emotion_tag", sa.Text(), nullable=True),
        sa.Column("plan_adherence", sa.Float(), nullable=True),
        sa.Column("mistakes", TEXT_ARRAY, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    rule_config_table = op.create_table(
        "rule_config",
        sa.Column("rule_id", sa.Text(), primary_key=True),
        sa.Column("value", JSONB, nullable=False),
        sa.Column("pending_value", JSONB, nullable=True),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("changed_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "discipline_daily",
        sa.Column("date", sa.Date(), primary_key=True),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("violations", sa.Integer(), server_default="0"),
        sa.Column("details", JSONB, nullable=True),
    )
    op.create_table(
        "positions_snapshot",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("taken_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("data", JSONB, nullable=False),
    )
    op.create_table(
        "audit_log",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("actor", sa.Text(), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("details", JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "notifications",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("channel", sa.Text(), nullable=False),
        sa.Column("payload", JSONB, nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.bulk_insert(
        rule_config_table,
        [{"rule_id": rule_id, "value": val} for rule_id, val in RULE_SEEDS],
    )


def downgrade() -> None:
    for table in [
        "notifications",
        "audit_log",
        "positions_snapshot",
        "discipline_daily",
        "rule_config",
        "journal_entries",
        "trades",
        "orders",
        "rule_evaluations",
        "proposals",
        "agent_runs",
        "agent_config",
        "watchlist",
        "kite_session",
        "provider_keys",
        "settings",
    ]:
        op.drop_table(table)
