# Phase 4 — Manual 1-Lot Live Validation Checklist

Complete every item before placing any real-money order in **Approval** mode:

1. **Paper UAT:** >= 4 weeks of paper trading completed and reviewed in Journal.
2. **Rules & Kill Switch:** All unit/property/failure-injection tests pass; Kill Switch tested in Paper mode.
3. **Static IP & Kite:** VPS static public IP whitelisted in Kite Connect developer console; daily Kite login verified for 5 consecutive days.
4. **Mode & Limits:**
   - `MODE=approval` (never `auto`)
   - `AUTO_MODE_ENABLED=false`
   - `R16` (`max_lots=1`) set to minimal quantity.
5. **First Live Trade Test:**
   - Trigger analysis on a liquid NSE equity or 1-lot index option.
   - Verify proposal card appears with `RulesEngine = PASS`.
   - Tap **Approve** in UI or Telegram.
   - Confirm order tag `AD...` in Kite Orders, SL order placed after fill, and `reconcile_positions` reports `matched: true`.
