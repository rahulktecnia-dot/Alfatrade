# AlphaDesk AI — Operations Runbook

## Daily Trading Morning Checklist (08:45 IST)
1. Verify container health: `docker compose ps` and `curl -s http://localhost:8000/health`.
2. Log in to AlphaDesk UI with owner password + TOTP.
3. Click **Login to Kite** (required daily because Kite tokens expire ~06:00 IST).
4. Confirm `MODE=paper` (or `approval` after 4+ weeks paper UAT) and `AUTO_MODE_ENABLED=false`.
5. Complete the pre-market checklist before 09:15 IST.

## End-of-Day Routine (15:35 IST)
1. Verify all MIS positions are squared off.
2. Run database backup (`./deploy/backup.sh`).
3. Review journal entries and rule-evaluation logs.

## Kill-Switch Drill (Weekly)
1. Trigger Kill Switch in Paper mode.
2. Verify all pending orders are cancelled, system state transitions to `KILLED`, and unlock requires owner PIN.
