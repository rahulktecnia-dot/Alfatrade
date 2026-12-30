import hashlib
import json
import time
import uuid
from typing import TypeVar

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import decrypt_secret
from app.llm.cost import check_daily_budget, estimate_cost_inr
from app.llm.providers import DEFAULT_MODELS, LLMProviderAdapter, get_provider_adapter
from app.llm.validate import build_repair_prompt, parse_and_validate
from app.models.db import AgentRun, ProviderKey

T = TypeVar("T", bound=BaseModel)


class LLMOutputError(Exception):
    """Raised when LLM calls fail, exceed budget, or produce invalid output."""


def resolve_provider_api_key(
    provider: str,
    db: Session | None = None,
    settings: Settings | None = None,
) -> str | None:
    """Resolve API key from encrypted DB table first, then environment fallback."""
    cfg = settings or get_settings()
    if db is not None:
        row = db.get(ProviderKey, provider.lower())
        if row is not None and row.encrypted_key:
            try:
                return decrypt_secret(row.encrypted_key, settings=cfg)
            except Exception:
                pass

    env_map = {
        "anthropic": cfg.anthropic_api_key,
        "gemini": cfg.google_api_key,
        "openai": cfg.openai_api_key,
        "deepseek": cfg.deepseek_api_key,
    }
    key = env_map.get(provider.lower(), "")
    return key or None


async def generate(
    agent: str,
    messages: list[dict[str, str]],
    schema: type[T],
    provider: str,
    model: str | None = None,
    temperature: float = 0.2,
    timeout: int = 30,
    fallback_chain: list[tuple[str, str | None]] | None = None,
    db: Session | None = None,
    settings: Settings | None = None,
    run_id: uuid.UUID | None = None,
    adapter_overrides: dict[str, LLMProviderAdapter] | None = None,
) -> T:
    """
    Unified LLM Gateway (BUILD_SPEC Section 6.3):
    1) Enforce daily budget cap
    2) Call provider (or fallback chain on outage)
    3) Parse & validate JSON against Pydantic schema
    4) On invalid output -> 1 repair retry
    5) Log every attempt to agent_runs
    """
    cfg = settings or get_settings()
    if db is not None and not check_daily_budget(db, cfg.llm_daily_budget_inr):
        raise LLMOutputError("Daily LLM budget cap exceeded")

    candidates: list[tuple[str, str | None]] = [(provider, model)]
    if fallback_chain:
        candidates.extend(fallback_chain)

    input_hash = hashlib.sha256(
        json.dumps(messages, sort_keys=True).encode("utf-8")
    ).hexdigest()[:16]
    effective_run_id = run_id or uuid.uuid4()
    last_error: Exception | None = None

    for prov_name, prov_model in candidates:
        prov = prov_name.lower().strip()
        chosen_model = prov_model or DEFAULT_MODELS.get(prov, "")
        api_key = resolve_provider_api_key(prov, db=db, settings=cfg)
        if not api_key:
            last_error = LLMOutputError(f"No API key configured for provider={prov}")
            continue

        adapter = (
            adapter_overrides[prov]
            if adapter_overrides and prov in adapter_overrides
            else get_provider_adapter(prov)
        )

        started = time.monotonic()
        try:
            raw = await adapter.complete(
                messages=messages,
                model=chosen_model,
                api_key=api_key,
                temperature=temperature,
                timeout=timeout,
            )
            tokens_in = raw.tokens_in
            tokens_out = raw.tokens_out
            try:
                parsed = parse_and_validate(raw.text, schema)
            except Exception as parse_exc:
                repair_messages = [
                    *messages,
                    {"role": "assistant", "content": raw.text},
                    {"role": "user", "content": build_repair_prompt(raw.text, parse_exc, schema)},
                ]
                repaired = await adapter.complete(
                    messages=repair_messages,
                    model=chosen_model,
                    api_key=api_key,
                    temperature=0.0,
                    timeout=timeout,
                )
                tokens_in += repaired.tokens_in
                tokens_out += repaired.tokens_out
                parsed = parse_and_validate(repaired.text, schema)

            latency_ms = int((time.monotonic() - started) * 1000)
            if db is not None:
                db.add(
                    AgentRun(
                        id=uuid.uuid4(),
                        run_id=effective_run_id,
                        agent_name=agent,
                        input_hash=input_hash,
                        prompt_version="v1",
                        model=f"{prov}:{chosen_model}",
                        output_json=parsed.model_dump(mode="json"),
                        tokens_in=tokens_in,
                        tokens_out=tokens_out,
                        cost_inr=estimate_cost_inr(prov, tokens_in, tokens_out),
                        latency_ms=latency_ms,
                        status="OK",
                    )
                )
                db.commit()
            return parsed
        except Exception as exc:
            last_error = exc
            latency_ms = int((time.monotonic() - started) * 1000)
            if db is not None:
                db.add(
                    AgentRun(
                        id=uuid.uuid4(),
                        run_id=effective_run_id,
                        agent_name=agent,
                        input_hash=input_hash,
                        prompt_version="v1",
                        model=f"{prov}:{chosen_model}",
                        output_json={"error": str(exc)[:300]},
                        tokens_in=0,
                        tokens_out=0,
                        cost_inr=estimate_cost_inr(prov, 0, 0),
                        latency_ms=latency_ms,
                        status="FAILED",
                    )
                )
                db.commit()

    raise LLMOutputError(f"All LLM providers failed: {last_error}")
