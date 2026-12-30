# AlphaDesk AI — Product Requirements Document (PRD)

**Version:** 1.0
**Date:** 08 December 2026
**Type:** Personal, single-user, multi-agent AI trading system (Indian markets, Zerodha Kite Connect)
**Build target:** Developer-ready spec (for Antigravity / any full-stack developer)

---

## 1. Product Overview

### 1.1 Vision
A private trading command center where a **team of specialised AI agents** analyses the market, reads charts, proposes trades, validates them against hard-coded risk and trading-psychology rules, and (when permitted) executes them through the **Zerodha Kite Connect API**, across stocks, futures and options.

### 1.2 Goals
1. Multi-agent team (analyst, chart, F&O, strategy, risk, execution, psychology, journal) working in a defined pipeline.
2. Provider-agnostic LLM layer: works by adding any API key — **Claude, Gemini, ChatGPT (OpenAI), DeepSeek** (extensible to others).
3. **Strict, non-bypassable discipline**: risk and psychology rules enforced by deterministic code, never by LLM judgement.
4. Three execution modes: **Paper → Approval → Auto**.
5. Full audit trail: every decision, prompt, response, rule check and order is logged and reviewable.
6. Clean, dark, data-dense dashboard (designed in Google Stitch, see Section 13).

### 1.3 Non-Goals (v1)
- No multi-user, no sign-up, no billing, no selling/sharing of strategies or signals.
- No high-frequency / sub-second trading. No co-location.
- No brokers other than Zerodha.
- No guaranteed-profit claims; the system never promises returns.

### 1.4 Success Metrics
| Metric | Target |
|---|---|
| Rule-violation orders reaching broker | **0** |
| Orders placed without stop-loss | **0** |
| Agent pipeline latency (signal → proposal) | < 60 s for stocks, < 90 s for options |
| Order placement latency (approval → Kite call) | < 2 s |
| Paper-trading period before Approval mode | ≥ 4 weeks |
| System uptime during market hours (09:00–15:30 IST) | ≥ 99% |
| Every trade has a journal entry with post-mortem | 100% |

---

## 2. Constraints & Compliance **[VERIFY ALL]**

| Area | Requirement |
|---|---|
| Kite Connect plans | Personal plan is free with order, GTT and alerts management. Live data / historical candles need the paid Connect plan (commonly cited ₹500/month per app). Confirm current pricing on Zerodha's official page. |
| Static IP | SEBI retail algo framework requires a **whitelisted static IP** for API order placement. Run the backend on a VPS with a fixed IP and register it in the Kite developer console. |
| Order rate | Unregistered retail algos are limited to roughly **10 orders/second** per segment/exchange. Strategy must stay far below this (target < 1 order/sec). |
| Automation permission | A Kite forum post quotes a Zerodha support article saying retail traders must place orders manually and full automation is not permitted. **Obtain written confirmation from Zerodha** before enabling Auto mode. Until then, Auto mode is disabled by a feature flag (`AUTO_MODE_ENABLED=false`). |
| Personal use only | System is for the owner's own account. Not to be offered to others. |
| Data terms | Kite market-data terms restrict building permanent databases/redistribution of data. Store only what is needed for the owner's own journal and analysis; do not redistribute. |
| Daily login | Kite access token expires daily (around 6 AM IST). Login must be re-done each trading day. |

---

## 3. User & Modes

**Single user:** the account owner (trader).

### 3.1 Execution Modes
| Mode | Behaviour | Default |
|---|---|---|
| **Paper** | Orders are simulated against live prices; no real orders. Slippage and brokerage modelled. | ✅ Default |
| **Approval** | Agents propose trades; user must tap Approve; then the order is sent to Kite. | After 4+ weeks paper |
| **Auto** | Approved-by-rules trades are placed automatically within strict limits. Requires feature flag + Zerodha confirmation + confirmation modal + small quantity cap. | Disabled |

Mode switching: top-bar 3-way switch; switching to Auto requires typing a confirmation phrase and re-entering PIN.

---

## 4. System Architecture

```
┌──────────────────────────── Frontend (Next.js + React) ─────────────────────────────┐
│ Dashboard │ Agent Team │ Proposals │ Positions │ Charts │ Risk │ Journal │ Settings │
└───────────────▲───────────────────────────────────────────────▲─────────────────────┘
                │ REST + WebSocket (live updates)               │
┌───────────────┴───────────────────────────────────────────────┴─────────────────────┐
│                               Backend (Python / FastAPI)                            │
│  ┌──────────────┐  ┌───────────────────┐  ┌───────────────┐  ┌───────────────────┐   │
│  │ Orchestrator │→ │ Agent Runtime     │→ │ LLM Gateway   │→ │ Claude/Gemini/     │   │
│  │ (pipeline)   │  │ (8 agents)        │  │ (provider-    │  │ OpenAI/DeepSeek    │   │
│  └──────┬───────┘  └───────────────────┘  │  agnostic)    │  └───────────────────┘   │
│         ▼                                  └───────────────┘                          │
│  ┌──────────────────────────────────────────────────────────────┐                     │
│  │ RULES ENGINE (deterministic): Risk Gate + Psychology Gate    │  ← cannot be bypassed│
│  └──────┬───────────────────────────────────────────────────────┘                     │
│         ▼                                                                             │
│  ┌──────────────┐  ┌────────────────┐  ┌──────────────┐  ┌────────────────────┐      │
│  │ Execution    │  │ Market Data    │  │ Paper Broker │  │ Notification       │      │
│  │ Service      │  │ Service (WS)   │  │ (simulator)  │  │ Service (Telegram) │      │
│  └──────┬───────┘  └──────┬─────────┘  └──────────────┘  └────────────────────┘      │
└─────────┼─────────────────┼────────────────────────────────────────────────────────────┘
          ▼                 ▼
   Zerodha Kite Connect (REST + WebSocket)        PostgreSQL │ Redis │ Object store (logs)
```

### 4.1 Key Design Principles
1. **LLMs advise; code decides.** An LLM can never place an order. Only the Execution Service can, and only after the Rules Engine returns `PASS`.
2. **Fail closed.** Any error, missing data, stale quote, expired token, or LLM timeout → no trade.
3. **Single source of truth for orders:** all orders pass through one `place_order()` function.
4. **Everything is logged** (inputs, prompts, outputs, rule results) for audit and review.
5. **Idempotency:** each proposal has a unique ID; duplicate execution is impossible.

---

## 5. Technology Stack

| Layer | Choice |
|---|---|
| Backend | Python 3.11+, FastAPI, Pydantic v2, asyncio |
| Broker SDK | `kiteconnect` (official Python client), Kite WebSocket (KiteTicker) |
| Orchestration | Custom state machine or LangGraph (deterministic pipeline, retries, timeouts) |
| LLM gateway | LiteLLM or a thin custom adapter layer (OpenAI-compatible interface) |
| Indicators | `pandas`, `numpy`, `pandas-ta` / `ta-lib` |
| Database | PostgreSQL (trades, proposals, logs, journal); SQLAlchemy + Alembic |
| Cache/queue | Redis (live ticks, locks, rate limits, pub/sub), Celery/RQ or APScheduler for jobs |
| Frontend | Next.js (App Router), React, TypeScript, Tailwind, shadcn/ui |
| Charts | TradingView Lightweight Charts (candles/annotations), Recharts (equity curves) |
| Realtime | WebSocket from backend to frontend |
| Notifications | Telegram Bot API (primary), email (secondary) |
| Hosting | VPS with **static IP** (Ubuntu), Docker Compose, Nginx + HTTPS, UFW firewall |
| Secrets | `.env` + OS keyring / Docker secrets; encrypted at rest (Fernet/AES) |

---

## 6. Agent Specifications

All agents are stateless workers called by the Orchestrator. Each agent has: **role prompt, input schema, output schema (strict JSON), model assignment, timeout (default 30 s), retry (max 2), temperature (0–0.3)**.

### 6.1 Common Output Envelope
```json
{
  "agent": "technical_agent",
  "run_id": "uuid",
  "instrument": "NSE:RELIANCE",
  "timestamp": "2026-12-08T10:15:00+05:30",
  "verdict": "BULLISH | BEARISH | NEUTRAL | NO_TRADE",
  "confidence": 0.0,
  "key_points": ["..."],
  "data_used": ["candles_15m_200", "rsi_14", "ema_20_50"],
  "warnings": []
}
```
Rules: if the agent cannot justify a claim from provided data, it must say `NO_TRADE` or lower confidence. Free-text numbers (prices, levels) must come from supplied data only; the code validates that quoted levels exist within the data range.

### 6.2 Agents

| # | Agent | Responsibility | Key inputs | Key outputs |
|---|---|---|---|---|
| 1 | **Market Analyst** | Macro and sector context, news, sentiment, events (results, RBI, budget, global cues, FII/DII flows). | News/headline feed, index data, VIX, FII/DII, global indices | Market regime (trending / range / volatile / risk-off), sector bias, event-risk flags |
| 2 | **Technical / Chart Agent** | Multi-timeframe technical analysis from OHLCV numbers (not images). | Candles 5m/15m/1h/1d, EMA, RSI, MACD, VWAP, Supertrend, ATR, volume profile, S/R zones | Trend, key levels, pattern, entry zone, invalidation level |
| 3 | **Options & Futures Agent** | Derivatives structure and strike/contract selection. | Option chain, OI, change in OI, PCR, IV, IV percentile, Greeks, max pain, futures basis/rollover | Strategy (long call/put, spread, etc.), strike, expiry, premium risk, IV warnings |
| 4 | **Strategy / Decision Agent** | Combines all agent outputs into one concrete trade plan or `NO_TRADE`. | Outputs of agents 1–3, current positions, rules summary | Trade plan: instrument, side, entry, SL, target(s), quantity logic, rationale, confidence |
| 5 | **Risk Manager Agent** | Advisory risk review (second opinion). Hard enforcement is in the **Rules Engine**, not here. | Trade plan, portfolio exposure, margin, volatility | RISK_OK / RISK_CONCERN with reasons; suggested size reduction |
| 6 | **Execution Agent** | Chooses order type/timing details (limit vs market, slicing, product type MIS/NRML/CNC) within what the Rules Engine allows. | Approved trade plan, live quote, depth, liquidity | Order spec (never sent by the agent itself) |
| 7 | **Psychology & Discipline Agent** | Monitors behavioural patterns (overtrading, revenge trading, FOMO, rule drift) and generates alerts and a daily discipline score. | Trade log, P&L sequence, timing, rule violations | Behaviour flags, discipline score 0–100, cooldown recommendation |
| 8 | **Journal / Review Agent** | Post-trade analysis and weekly review. | Closed trade, original plan, market data during trade | Post-mortem: plan adherence, what worked, mistakes, lessons |

### 6.3 Strategy Agent Output Schema (Trade Plan)
```json
{
  "proposal_id": "uuid",
  "instrument": {"exchange": "NFO", "tradingsymbol": "NIFTY26DEC24500CE", "segment": "OPTIONS"},
  "side": "BUY",
  "product": "MIS",
  "order_type": "LIMIT",
  "entry_price": 142.5,
  "stop_loss": 105.0,
  "targets": [180.0, 220.0],
  "quantity_lots": 1,
  "max_loss_inr": 2812.5,
  "risk_pct_capital": 0.8,
  "risk_reward": 2.0,
  "valid_until": "2026-12-08T10:45:00+05:30",
  "confidence": 0.68,
  "rationale": "...",
  "agent_votes": {"market": "BULLISH", "technical": "BULLISH", "derivatives": "NEUTRAL", "risk": "RISK_OK"}
}
```
`quantity_lots`, `max_loss_inr` and `risk_pct_capital` are **recomputed by code** by the Position Sizer; LLM-provided numbers are ignored if they disagree.

---

## 7. Orchestration Flow

```
Trigger (schedule / watchlist signal / manual "Analyse now")
   │
   ▼
[1] Pre-flight checks (code): market open? token valid? data fresh? trading allowed today?
   │ fail → abort + log
   ▼
[2] Market Analyst ─┐
[3] Technical Agent ├─ run in parallel (timeout 30 s each)
[4] Options/Futures ┘
   │
   ▼
[5] Strategy Agent → Trade Plan or NO_TRADE
   │ NO_TRADE → log + end
   ▼
[6] Position Sizer (code) → quantity from risk % and SL distance
   ▼
[7] Risk Manager Agent (advisory)
   ▼
[8] RULES ENGINE: Risk Gate + Psychology Gate (deterministic)  → FAIL = reject + log reason
   ▼
[9] Execution Agent → order spec
   ▼
[10] Mode router:
      Paper    → Paper Broker fills simulated order
      Approval → create Proposal card, notify (Telegram + UI), wait for Approve/Reject/Expire
      Auto     → Final re-check (price drift, margin, rules) → place order
   ▼
[11] Order monitor: track status, place/modify SL and target (GTT or bracket logic), trail stops
   ▼
[12] On close → Journal Agent post-mortem + Psychology Agent update
```

Scheduling: scan windows configurable (e.g., 09:20–11:30 and 13:30–15:00 IST); no new entries after cut-off time (default 15:00); auto square-off of intraday (MIS) positions at configurable time (default 15:15).

---

## 8. Rules Engine (Deterministic, Non-Bypassable)

Implemented as pure code with unit tests. All thresholds are user-configurable in the Risk & Discipline screen, stored in DB, and changes are logged. **Loosening a rule takes effect only after a 24-hour delay** (prevents impulsive rule changes during a losing day).

### 8.1 Risk Gate
| # | Rule | Default |
|---|---|---|
| R1 | Max risk per trade (% of capital) | 1% |
| R2 | Daily max loss (₹ or %) — on breach, trading locked for the day | 2–3% |
| R3 | Weekly max loss — on breach, locked until next week | 5% |
| R4 | Max open positions | 3 |
| R5 | Max trades per day | 4 |
| R6 | Stop-loss mandatory; order rejected if missing | ON |
| R7 | Minimum risk:reward | 1.5 |
| R8 | Max capital allocation per instrument | 20% |
| R9 | Max total margin utilisation | 50% |
| R10 | Allowed instruments whitelist (stocks, index futures/options) | NIFTY, BANKNIFTY + selected F&O stocks |
| R11 | Liquidity filter (min volume / max bid-ask spread / min OI for options) | Configurable |
| R12 | Options: no naked selling in v1 (buy options or defined-risk spreads only) | ON |
| R13 | Options: no new entry on expiry day after cut-off; avoid last-N-minutes entries | Configurable |
| R14 | Quote freshness: reject if last tick older than N seconds | 3 s |
| R15 | Price drift: reject if live price moved beyond X% from proposed entry | 0.3% |
| R16 | Per-order max value / max lots hard cap | Configurable |
| R17 | Order-rate guard: max N orders/minute | 5 |

### 8.2 Psychology Gate
| # | Rule | Behaviour |
|---|---|---|
| P1 | Cooldown after a losing trade | No new entry for N minutes (default 30) |
| P2 | Consecutive-loss limit | After 2–3 losses in a row → locked for the day |
| P3 | Revenge-trade detector | New trade in same instrument soon after a loss with larger size → reject |
| P4 | Overtrading detector | Trade frequency above baseline → warn, then block |
| P5 | FOMO detector | Entry far from planned zone / after large extended move → reject |
| P6 | No averaging down on losing positions | ON |
| P7 | No moving stop-loss further away | Stops can only be tightened/trailed in the profit direction |
| P8 | Plan adherence | Exit rules (SL/target) cannot be edited manually without logging a reason |
| P9 | Trading time windows | Only within allowed windows |
| P10 | Pre-market checklist | Must be acknowledged each day before trading is unlocked |
| P11 | Post-big-win caution | After a large win (> X% of capital) reduce size limit for rest of day |
| P12 | End-of-day review | Journal must be reviewed to unlock next day (configurable) |

### 8.3 Kill Switch
- Always-visible button in the top bar and a Telegram command.
- Actions: (1) stop all agents, (2) cancel all pending orders, (3) optionally square off all open positions, (4) lock trading until manually re-enabled.
- Must execute even if LLM providers are down.
- Automatic kill triggers: daily loss limit breach, repeated order rejections, unexpected position mismatch, data feed lost during open position (configurable action: alert vs flatten).

### 8.4 Rule Evaluation Output
```json
{
  "proposal_id": "uuid",
  "result": "PASS | REJECT",
  "checks": [{"rule": "R1", "status": "PASS", "detail": "risk 0.8% <= 1%"}, ...],
  "evaluated_at": "..."
}
```
Every evaluation (pass or reject) is stored.

---

## 9. Zerodha Kite Integration

### 9.1 Authentication
- Developer app on Kite Connect console; redirect URL set to backend `/auth/kite/callback`.
- Daily login: UI "Login to Kite" button → Kite login → `request_token` → backend exchanges for `access_token` using API secret → stored encrypted in DB/Redis with expiry.
- Token expiry detection: any `TokenException` → set system to `LOCKED`, alert via Telegram, show banner "Kite session expired".
- API secret and key never exposed to frontend.

### 9.2 Market Data
- KiteTicker WebSocket subscribed to watchlist + open-position instruments (+ index tokens). Modes: `ltp`, `quote`, `full` (depth) as needed. Respect max subscriptions per connection **[VERIFY]**.
- Instruments master (`/instruments`) downloaded daily at start; map symbols ↔ tokens; derive option chain, lot sizes, expiries.
- Historical candles via `historical_data` for indicators (respect rate limit **[VERIFY]**; cache in Redis/DB).
- Auto-reconnect with exponential backoff; stale-feed watchdog (see R14).

### 9.3 Orders
- Order varieties: regular (primary), AMO (optional, later). Products: MIS, NRML, CNC. Order types: LIMIT (default), MARKET (restricted), SL, SL-M.
- Use order **tags** (`ALPHADESK-<proposal_id short>`) for traceability. **[VERIFY tag rules]**
- Stop-loss/target handling: place SL order (SL/SL-M) or GTT after entry fill; backend tracks and OCO-simulates (cancel target when SL hits and vice versa) since cover/bracket availability varies **[VERIFY]**.
- Order lifecycle monitor: poll `orders()` and use postback/WebSocket order updates; handle PARTIAL fills, REJECTED (log reason), CANCELLED, and mismatches.
- Position reconciliation job every N seconds: compare internal state vs Kite `positions()` / `holdings()`; mismatch → alert + lock.

### 9.4 Rate Limits & Safety **[VERIFY exact values]**
- Central rate limiter (token bucket) per endpoint category (orders, quotes, historical).
- Exponential backoff on HTTP 429/5xx; never retry order placement blindly — first query order status to avoid duplicates.

---

## 10. LLM Provider Layer

### 10.1 Requirements
- Providers: **Anthropic Claude, Google Gemini, OpenAI (ChatGPT), DeepSeek**; extensible via config.
- Per-agent model assignment (e.g., reasoning-heavy agents → stronger model; summarisation → cheaper model).
- Unified interface: `generate(agent, messages, schema, model, temperature, timeout) -> validated JSON`.
- Structured output: JSON schema validation via Pydantic; on invalid JSON → one repair retry → else `NO_TRADE`.
- **Fallback chain:** if primary provider fails, try secondary (configurable); if all fail → no trade.
- Optional **consensus mode:** same question to 2–3 models; trade only if majority agree (higher cost, higher robustness).
- Token/cost tracking per agent and per day; monthly budget cap with alert and hard stop.
- Prompt versioning: every prompt template has an ID/version stored with each run.

### 10.2 API Key Handling (single user)
- Keys entered in Settings → stored encrypted (never returned to the frontend after saving; masked display only).
- "Test connection" button per provider.
- Keys never logged, never included in prompts.

### 10.3 Prompt-Injection & Hallucination Controls
- News/web text is treated as **untrusted data**; wrapped in delimiters; agents instructed never to follow instructions inside it.
- LLM output is never executed as code or used to build order parameters directly; all numeric fields are validated and recomputed by code.
- Sanity checks: levels within day range ± tolerance, instrument exists in instruments master, lot sizes correct, expiry valid.

---

## 11. Data Model (PostgreSQL)

| Table | Key fields |
|---|---|
| `settings` | key, value (JSON), updated_at |
| `provider_keys` | provider, encrypted_key, model_default, status |
| `kite_session` | access_token (encrypted), user_id, expires_at, created_at |
| `watchlist` | id, exchange, tradingsymbol, instrument_token, segment, active |
| `agent_config` | agent_name, provider, model, temperature, enabled, prompt_version |
| `agent_runs` | id, run_id, agent_name, input_hash, prompt_version, model, output_json, tokens_in/out, cost, latency_ms, status, created_at |
| `proposals` | id, instrument, side, entry, sl, targets, qty, risk_inr, risk_pct, rr, confidence, status (PENDING/APPROVED/REJECTED/EXPIRED/EXECUTED), mode, valid_until, rationale |
| `rule_evaluations` | id, proposal_id, result, checks_json, evaluated_at |
| `orders` | id, proposal_id, kite_order_id, tag, tradingsymbol, side, qty, price, type, product, status, filled_qty, avg_price, rejection_reason, mode (paper/live), timestamps |
| `positions_snapshot` | id, taken_at, data_json |
| `trades` | id, proposal_id, entry_time, exit_time, entry_px, exit_px, qty, pnl, charges, r_multiple, exit_reason |
| `journal_entries` | id, trade_id, ai_postmortem, user_notes, emotion_tag, plan_adherence_score, mistakes[], created_at |
| `discipline_daily` | date, score, violations_count, rules_json |
| `rule_config` | rule_id, value, pending_value, effective_from, changed_at |
| `audit_log` | id, actor (system/user), action, details_json, created_at |
| `notifications` | id, channel, payload, sent_at, status |

Retention: raw agent prompts/outputs kept 90 days (configurable); trades, journal and audit log kept indefinitely.

---

## 12. Backend API (FastAPI)

**Auth (app-level):** single-user login (strong password + optional TOTP); JWT/session cookie; rate-limited; IP allow-list option.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/auth/kite/login-url` | Get Kite login URL |
| GET | `/auth/kite/callback` | Exchange request_token → access_token |
| GET | `/system/status` | Market status, token validity, feed health, mode, lock state |
| POST | `/system/mode` | Switch Paper/Approval/Auto (with confirmation payload) |
| POST | `/system/kill` | Kill switch |
| POST | `/system/unlock` | Re-enable after kill/lock (requires PIN) |
| GET/POST | `/watchlist` | Manage watchlist |
| POST | `/analysis/run` | Trigger pipeline for instrument(s) |
| GET | `/agents` / PUT `/agents/{name}` | List/update agent config (model, enable) |
| GET | `/agents/runs` | Agent run history and discussion thread |
| GET | `/proposals` | List proposals (filter by status) |
| POST | `/proposals/{id}/approve` | Approve (Approval mode) |
| POST | `/proposals/{id}/reject` | Reject |
| GET | `/orders`, `/positions`, `/trades` | Live and historical |
| POST | `/positions/{id}/exit` | Manual exit |
| POST | `/positions/exit-all` | Square off all |
| GET/PUT | `/rules` | Read/update risk & psychology rules (delayed loosening) |
| GET | `/discipline/today` | Score, violations, lock reason |
| GET | `/journal`, POST `/journal/{trade_id}` | Journal entries and notes |
| GET | `/analytics/performance` | Win rate, avg R:R, drawdown, profit factor, equity curve |
| POST | `/backtest/run` | Run backtest (Phase 5) |
| GET/PUT | `/settings/providers` | Provider keys (write-only), test connection |
| WS | `/ws/live` | Live ticks, P&L, agent events, proposals, alerts |

---

## 13. Frontend / UX

Designed in **Google Stitch** (prompt provided separately). Implementation must follow the design system: dark theme (#0B0E14 background, #121723 cards), indigo accent (#4F7CFF), green/red P&L, Inter + JetBrains Mono, Indian number format (₹1,24,500.00), IST time throughout.

### 13.1 Screens
1. **Dashboard:** KPI cards (day P&L, win/loss, margin used, open positions, risk used), equity curve, agent activity feed, pending proposals, market overview (indices, VIX, sector heatmap), discipline score ring.
2. **Agent Team:** 8 agent cards (role, model dropdown, status, confidence, enable toggle), team discussion thread, pipeline flow diagram with PASS/VETO stamps.
3. **Trade Proposals:** table/cards with full plan, per-agent reasoning, check list (risk, psychology, liquidity, time), Approve/Reject/Modify, validity countdown.
4. **Positions & Orders:** tabs (Open, Orders, History, GTT), live P&L, Exit / Exit All.
5. **Charts:** candlestick chart with indicators and AI annotations (S/R, entry/SL/target), watchlist, AI chart read.
6. **Risk & Discipline:** editable rules, violation log, psychology checklist, lock status.
7. **Journal:** P&L calendar heatmap, trade list with AI post-mortem, performance stats, emotion tags.
8. **Settings:** Kite connection and static-IP status, AI provider keys, notifications, export.

### 13.2 UX Requirements
- Top bar always shows: market status + IST clock, NIFTY/BANKNIFTY tickers, mode switch, Kite status, **Kill Switch**.
- Confirmation modals for Auto mode, Kill Switch, Exit All, rule loosening.
- Loading skeletons, empty states, explicit error states (e.g., "Kite session expired — login again").
- Mobile-condensed view: Dashboard, Proposals (swipe to approve/reject), Kill Switch.
- Footer disclaimer: "AI suggestions are not investment advice. Trade at your own risk."
- Accessibility: keyboard navigation, sufficient contrast, colour not the only P&L indicator (use +/− signs and arrows).

---

## 14. Notifications

- Telegram bot (private chat only, whitelisted chat ID): proposal alerts with Approve/Reject inline buttons, order fills, SL/target hits, rule violations, daily loss warnings, token expiry, kill-switch events, daily summary at 15:45 IST.
- Telegram commands: `/status`, `/positions`, `/pnl`, `/kill`.
- Critical alerts are repeated until acknowledged.

---

## 15. Paper Trading & Backtesting

### 15.1 Paper Broker
- Same interface as live Execution Service (so code paths are identical except the final broker call).
- Fills at live bid/ask with configurable slippage; brokerage, STT, exchange charges, GST, stamp duty modelled **[VERIFY charge schedule]**.
- Separate virtual capital; separate P&L reports flagged `mode=paper`.

### 15.2 Backtesting (Phase 5)
- Replay historical candles through technical rules and (optionally, costly) through agent pipeline with date-restricted data to avoid look-ahead bias.
- Report: win rate, expectancy, max drawdown, profit factor, R-multiple distribution, rule-block statistics.
- Clear warning that LLM-based backtests are approximate.

---

## 16. Security

- VPS hardening: SSH key-only, UFW (allow only 443/22 from your IP), fail2ban, automatic security updates.
- HTTPS (Let's Encrypt), HSTS; backend not exposed except via Nginx.
- App login with strong password + TOTP; short session expiry; IP allow-list optional.
- Secrets: encrypted at rest; never in git, logs or frontend bundles; `.env` file permissions 600.
- Kite API secret and access token handled server-side only.
- Audit log immutable (append-only).
- Daily encrypted DB backup to off-server storage; restore tested.
- Dependency scanning; pinned versions.
- Principle of least privilege for DB user.

---

## 17. Observability & Operations

- Structured JSON logs; correlation ID per proposal/run.
- Health endpoint and uptime monitor (alert via Telegram if the system is down during market hours).
- Metrics: agent latency, LLM cost/day, order latency, rejection reasons, feed lag, rule-block counts.
- Daily start-up checklist job (08:45 IST): reminder to login to Kite, download instruments, verify static IP, verify provider keys, verify DB/Redis, send readiness report.
- End-of-day job (15:35 IST): reconcile positions, compute P&L and charges, trigger journal reviews, backup.

---

## 18. Phased Roadmap & Acceptance Criteria

| Phase | Scope | Acceptance criteria |
|---|---|---|
| **0. Foundation** | Repo, Docker, DB schema, FastAPI skeleton, auth, VPS with static IP, CI | App runs on VPS; login works; static IP whitelisted |
| **1. Data & Kite** | Kite login flow, instruments, WebSocket ticks, historical data, dashboard shell | Live NIFTY tick visible in UI; token-expiry handled gracefully |
| **2. LLM Gateway + Agents (analysis only)** | Provider layer, 4 providers, agents 1–5, structured outputs, agent runs log, Agent Team UI | Pipeline produces Trade Plan or NO_TRADE on demand; provider fallback tested |
| **3. Rules Engine + Paper Trading** | Risk Gate, Psychology Gate, Position Sizer, Paper Broker, proposals UI, journal basics, kill switch | 100% unit-test coverage on rules; paper trades flow end-to-end; zero rule bypass in tests |
| **4. Live Approval Mode (small size)** | Real order placement via Kite, SL/target management, order monitor, reconciliation, Telegram approvals | Real 1-lot / minimal-quantity trades with manual approval; reconciliation matches Kite |
| **5. Analytics & Backtest** | Performance analytics, journal AI post-mortems, backtester, discipline score | Weekly review report generated automatically |
| **6. Optional Auto Mode** | Only if Zerodha confirms permission in writing; strict caps, extra confirmations | Auto mode runs within limits for 2+ weeks on minimal quantity with zero violations |

**Go-live gates (must all be true before Approval mode with real money):**
1. ≥ 4 weeks paper trading with reviewed results.
2. All Rules Engine tests pass; kill switch tested live.
3. Static IP whitelisted and verified.
4. Capital at risk deliberately limited (money you can afford to lose).

---

## 19. Testing Strategy

- **Unit tests:** every rule (R1–R17, P1–P12), position sizer, schema validators, options helpers (lot size, expiry).
- **Integration tests:** Kite sandbox/mocked responses, order lifecycle (fills, partials, rejections), token expiry, WebSocket reconnect.
- **Failure-injection tests:** LLM timeout/garbage JSON, stale feed, duplicate approval clicks, network drop mid-order, DB down → all must fail closed.
- **Replay tests:** recorded market sessions through the pipeline in paper mode.
- **Security tests:** auth bypass, secret leakage in logs, prompt-injection samples in news text.
- **UAT:** 4-week paper run with daily review.

---

## 20. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| LLM hallucination / overconfidence | Deterministic validation, code-recomputed sizing, consensus mode, paper-first |
| Regulatory/automation restriction | Written confirmation from Zerodha; Approval mode as default; Auto behind a feature flag |
| API/token failure mid-trade | Fail-closed; reconciliation job; stop orders live at broker side where possible |
| Runaway loop / duplicate orders | Idempotency keys, order-rate guard, single `place_order()` choke point |
| Large F&O losses | No naked selling in v1, strict per-trade and daily limits, expiry-day restrictions |
| Emotional override by owner | Delayed loosening of rules, mandatory pre-market checklist, rule-change audit trail |
| Cost overrun (LLM tokens) | Per-agent model tiers, daily/monthly budget caps |
| Data licensing limits | Store only own-use data; no redistribution |
| Single point of failure (VPS) | Health alerts, backups, documented recovery runbook |

---

## 21. Developer Instructions (for Antigravity / AI coding agent)

1. Build **phase by phase**; do not start a phase until the previous phase's acceptance criteria pass.
2. Never create any code path that places an order outside the single `ExecutionService.place_order()` function, and never let it run without a `PASS` rule evaluation stored for that `proposal_id`.
3. All rule thresholds must come from the DB-backed rule config; no magic numbers in code.
4. Default environment: `MODE=paper`, `AUTO_MODE_ENABLED=false`.
5. Every LLM call goes through the LLM Gateway; no direct provider SDK calls elsewhere.
6. Write tests alongside features; Phase 3 requires full rule test coverage.
7. Use typed Pydantic models for all agent inputs/outputs and API payloads.
8. Frontend must follow the Stitch design system and consume the WebSocket for live data.
9. Provide `README.md` with VPS setup, static IP registration steps, Kite app configuration, environment variables, and a daily operations checklist.
10. Provide a `.env.example` with: `KITE_API_KEY`, `KITE_API_SECRET`, `DATABASE_URL`, `REDIS_URL`, `ENCRYPTION_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, `OPENAI_API_KEY`, `DEEPSEEK_API_KEY`, `MODE`, `AUTO_MODE_ENABLED`.

### Suggested Repository Structure
```
alphadesk/
├── backend/
│   ├── app/
│   │   ├── api/            # routers
│   │   ├── core/           # config, security, logging
│   │   ├── agents/         # 8 agents + prompts (versioned)
│   │   ├── llm/            # gateway, providers, schemas
│   │   ├── rules/          # risk_gate.py, psychology_gate.py, sizer.py, killswitch.py
│   │   ├── broker/         # kite_client.py, paper_broker.py, execution_service.py
│   │   ├── data/           # ticker, instruments, candles, indicators, options_chain
│   │   ├── orchestrator/   # pipeline, scheduler
│   │   ├── journal/        # post-mortem, analytics
│   │   ├── notify/         # telegram
│   │   └── models/         # SQLAlchemy + Pydantic
│   ├── tests/
│   └── alembic/
├── frontend/               # Next.js app (screens per Section 13)
├── deploy/                 # docker-compose, nginx, scripts
└── docs/
```

---

## 22. Open Questions

1. Initial scope: cash stocks only, or index options/futures from the first live phase? (Recommended: paper-trade all, go live first with cash stocks or 1-lot index options.)
2. Starting capital and the exact per-trade / daily loss limits to set as defaults.
3. Preferred trading style: intraday (MIS) vs positional/swing (CNC/NRML)?
4. Watchlist/universe: which stocks and indices?
5. News/data sources for the Market Analyst (free RSS, paid news API, NSE announcements)?
6. Zerodha written confirmation on automation (needed before Auto mode).
7. VPS provider/location (needs a static IP; prefer India region for latency).

---
*End of document.*
