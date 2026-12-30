# AlphaDesk AI

Personal, single-user, multi-agent AI trading command center for Indian markets (Zerodha Kite Connect).

> **Disclaimer:** AI suggestions are not investment advice. Trade at your own risk.

## Architecture & Spec
- Product Requirements: [docs/PRD.md](docs/PRD.md)
- Implementation Spec: [BUILD_SPEC.md](BUILD_SPEC.md)
- Zerodha & Static IP Setup: [docs/ZERODHA_SETUP.md](docs/ZERODHA_SETUP.md)
- Operations Runbook: [docs/RUNBOOK.md](docs/RUNBOOK.md)

## Quick Start (Local / Docker)

1. Copy environment template and fill secrets:
   ```bash
   cp .env.example .env
   ```
   Generate a Fernet encryption key, Argon2 password hash, and TOTP secret:
   ```bash
   python -c "from cryptography.fernet import Fernet; print('ENCRYPTION_KEY=' + Fernet.generate_key().decode())"
   python -c "import pyotp; print('TOTP_SECRET=' + pyotp.random_base32())"
   python -c "from argon2 import PasswordHasher; print('ADMIN_PASSWORD_HASH=' + PasswordHasher().hash('your-strong-password'))"
   ```

2. Start all services (`db`, `redis`, `api`, `frontend`, `nginx`):
   ```bash
   docker compose up --build -d
   ```

3. Verify health:
   ```bash
   curl http://localhost:8000/health
   ```

## Safety Defaults
- `MODE=paper` (simulated execution; no real orders)
- `AUTO_MODE_ENABLED=false` (hard-disabled unless explicitly enabled with Zerodha written confirmation)

## Running Backend Tests & Checks
```bash
cd backend
pip install -e ".[dev]"
ruff check app tests
mypy app
pytest -v
```
