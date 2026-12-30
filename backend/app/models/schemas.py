from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class Instrument(BaseModel):
    exchange: Literal["NSE", "BSE", "NFO", "BFO"]
    tradingsymbol: str
    segment: Literal["EQ", "FUT", "OPT"]
    lot_size: int = 1


class AgentOutput(BaseModel):
    agent: str
    run_id: UUID
    instrument: str
    verdict: Literal["BULLISH", "BEARISH", "NEUTRAL", "NO_TRADE"]
    confidence: float = Field(ge=0, le=1)
    key_points: list[str]
    data_used: list[str]
    warnings: list[str] = []


class TradePlan(BaseModel):
    proposal_id: UUID
    instrument: Instrument
    side: Literal["BUY", "SELL"]
    product: Literal["MIS", "NRML", "CNC"]
    order_type: Literal["LIMIT", "MARKET", "SL", "SL-M"] = "LIMIT"
    entry_price: Decimal
    stop_loss: Decimal
    targets: list[Decimal]
    quantity_lots: int = 1
    confidence: float = Field(ge=0, le=1)
    rationale: str
    valid_until: datetime
    agent_votes: dict[str, str]


class RuleCheck(BaseModel):
    rule: str
    status: Literal["PASS", "REJECT", "WARN"]
    detail: str


class RuleResult(BaseModel):
    proposal_id: UUID
    result: Literal["PASS", "REJECT"]
    checks: list[RuleCheck]


class LoginRequest(BaseModel):
    password: str = Field(min_length=1)
    totp_code: str = Field(min_length=6, max_length=8)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int


class HealthResponse(BaseModel):
    status: Literal["ok"]
    env: str
    timestamp_ist: str


class SystemStatusResponse(BaseModel):
    status: Literal["OK", "LOCKED", "KILLED"]
    lock_reason: str | None = None
    mode: Literal["paper", "approval", "auto"]
    auto_mode_enabled: bool
    market_open: bool
    kite_connected: bool
    feed_healthy: bool
    timestamp_utc: str
    timestamp_ist: str


class WatchlistItemCreate(BaseModel):
    exchange: Literal["NSE", "BSE", "NFO", "BFO"]
    tradingsymbol: str
    instrument_token: int | None = None
    segment: str | None = None


class WatchlistItemOut(BaseModel):
    id: int
    exchange: str
    tradingsymbol: str
    instrument_token: int | None
    segment: str | None
    active: bool
