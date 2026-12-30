import logging
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models.db import Notification

logger = logging.getLogger(__name__)


async def send_telegram_message(
    text: str,
    reply_markup: dict[str, Any] | None = None,
    db: Session | None = None,
    settings: Settings | None = None,
) -> bool:
    """Send a Telegram message to the whitelisted owner chat ID and record it."""
    cfg = settings or get_settings()
    if not cfg.telegram_bot_token or not cfg.telegram_chat_id:
        if db is not None:
            db.add(
                Notification(
                    channel="telegram",
                    payload={"text": text, "skipped": "not_configured"},
                    status="skipped",
                )
            )
            db.commit()
        return False

    url = f"https://api.telegram.org/bot{cfg.telegram_bot_token}/sendMessage"
    payload: dict[str, Any] = {
        "chat_id": cfg.telegram_chat_id,
        "text": text,
        "parse_mode": "HTML",
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup

    status_str = "sent"
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
    except Exception as exc:
        logger.warning("Telegram send failed: %s", exc)
        status_str = "failed"

    if db is not None:
        db.add(
            Notification(
                channel="telegram",
                payload={"text": text},
                status=status_str,
            )
        )
        db.commit()
    return status_str == "sent"
