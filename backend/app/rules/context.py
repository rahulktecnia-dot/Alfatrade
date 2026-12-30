from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any


@dataclass
class RuleContext:
    capital: Decimal
    today_pnl: Decimal = Decimal("0")
    week_pnl: Decimal = Decimal("0")
    open_positions_count: int = 0
    open_symbols: list[str] = field(default_factory=list)
    trades_today: int = 0
    margin_used: Decimal = Decimal("0")
    instrument_allocation_inr: Decimal = Decimal("0")
    quote_age_sec: float = 0.0
    live_price: Decimal | None = None
    volume: int = 100_000
    bid_ask_spread_pct: float = 0.1
    option_oi: int = 100_000
    is_expiry_day: bool = False
    is_defined_risk_spread: bool = False
    orders_last_minute: int = 0
    consecutive_losses: int = 0
    minutes_since_last_loss: float | None = None
    last_loss_symbol: str | None = None
    last_loss_qty: int = 0
    proposed_qty: int = 1
    proposed_risk_pct: float = 0.5
    planned_entry_distance_pct: float = 0.0
    is_averaging_down: bool = False
    is_widening_stop: bool = False
    has_exit_edit_reason: bool = True
    premarket_checklist_done: bool = True
    eod_review_done: bool = True
    had_big_win_today: bool = False
    now_ist: datetime | None = None
    system_status: str = "OK"


DEFAULT_RULE_VALUES: dict[str, Any] = {
    "R1": 1.0,
    "R2": 2.0,
    "R3": 5.0,
    "R4": 3,
    "R5": 4,
    "R6": True,
    "R7": 1.5,
    "R8": 20.0,
    "R9": 50.0,
    "R10": ["NIFTY", "BANKNIFTY", "RELIANCE"],
    "R11": {"min_volume": 10000, "max_spread_pct": 0.5, "min_oi": 50000},
    "R12": True,
    "R13": "13:30",
    "R14": 3,
    "R15": 0.3,
    "R16": {"max_order_value_inr": 200000, "max_lots": 2},
    "R17": 5,
    "P1": 30,
    "P2": 2,
    "P3": True,
    "P4": True,
    "P5": True,
    "P6": True,
    "P7": True,
    "P8": True,
    "P9": [["09:25", "11:30"], ["13:30", "15:00"]],
    "P10": True,
    "P11": {"threshold_pct": 3.0, "size_factor": 0.5},
    "P12": False,
    "SYS_CUTOFF": "15:00",
    "SYS_SQUAREOFF": "15:15",
    "SYS_LOOSEN_DELAY": 24,
}
