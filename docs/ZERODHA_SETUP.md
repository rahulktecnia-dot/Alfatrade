# Zerodha Kite Connect & Static IP Setup

> **[VERIFY]** Zerodha/SEBI rules and Kite Connect pricing can change. Confirm all steps on Zerodha's official Kite Connect developer portal before going live.

## 1. Provision VPS with Static Public IP
1. Provision an Ubuntu LTS VPS in an **India region** (e.g., Mumbai) with a dedicated **static public IPv4 address**.
2. Harden the VPS:
   - SSH key-only login (`PasswordAuthentication no`).
   - UFW firewall: allow `443/tcp` (HTTPS) and `22/tcp` (from your personal IP only).
   - Enable `fail2ban` and `unattended-upgrades`.
3. Point your domain (e.g., `alphadesk.yourdomain.com`) to the VPS static IP and configure Let's Encrypt TLS in Nginx.

## 2. Create Kite Connect App
1. Log in to the [Kite Connect Developer Console](https://developers.kite.trade/).
2. Create a new app (`AlphaDesk AI`).
3. Set **Redirect URL** to:
   `https://YOUR_DOMAIN/api/auth/kite/callback`
4. Register your VPS **static public IP** in the app's IP whitelist / allowed IP settings as required by SEBI's retail algo framework.
5. Copy `API Key` and `API Secret` into `.env` (`KITE_API_KEY`, `KITE_API_SECRET`). Never commit `.env`.

## 3. Compliance Notes
- **Personal use only:** Do not offer signals or execution to other users.
- **Auto mode:** Keep `AUTO_MODE_ENABLED=false` unless you have written confirmation from Zerodha permitting automated order placement.
- **Daily login:** Kite `access_token` expires daily (~06:00 IST). Re-authenticate each trading morning before 09:00 IST.
