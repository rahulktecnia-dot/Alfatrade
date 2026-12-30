from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.audit import write_audit
from app.core.db import get_db
from app.models.db import AgentConfig, AgentRun

router = APIRouter(prefix="/api/agents", tags=["agents"])

DEFAULT_AGENTS = [
    ("market_analyst", "gemini", "gemini-2.5-flash"),
    ("technical", "openai", "gpt-4o-mini"),
    ("derivatives", "deepseek", "deepseek-chat"),
    ("strategy", "anthropic", "claude-sonnet-4-20250514"),
    ("risk_advisor", "anthropic", "claude-sonnet-4-20250514"),
    ("execution_advisor", "openai", "gpt-4o-mini"),
    ("psychology", "gemini", "gemini-2.5-flash"),
    ("journal", "gemini", "gemini-2.5-flash"),
]


class AgentConfigOut(BaseModel):
    agent_name: str
    provider: str
    model: str
    temperature: float
    enabled: bool
    prompt_version: str


class AgentConfigUpdate(BaseModel):
    provider: str | None = None
    model: str | None = None
    temperature: float | None = Field(default=None, ge=0.0, le=1.0)
    enabled: bool | None = None


@router.get("", response_model=list[AgentConfigOut])
def list_agents(
    _: str = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AgentConfigOut]:
    existing = {row.agent_name: row for row in db.scalars(select(AgentConfig)).all()}
    out: list[AgentConfigOut] = []
    for name, def_prov, def_model in DEFAULT_AGENTS:
        row = existing.get(name)
        out.append(
            AgentConfigOut(
                agent_name=name,
                provider=(row.provider if row and row.provider else def_prov),
                model=(row.model if row and row.model else def_model),
                temperature=row.temperature if row else 0.2,
                enabled=row.enabled if row else True,
                prompt_version=row.prompt_version if row else "v1",
            )
        )
    return out


@router.put("/{name}", response_model=AgentConfigOut)
def update_agent(
    name: str,
    payload: AgentConfigUpdate,
    current_user: str = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentConfigOut:
    valid_names = {a[0]: (a[1], a[2]) for a in DEFAULT_AGENTS}
    if name not in valid_names:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown agent")

    def_prov, def_model = valid_names[name]
    row = db.get(AgentConfig, name)
    if row is None:
        row = AgentConfig(
            agent_name=name,
            provider=payload.provider or def_prov,
            model=payload.model or def_model,
            temperature=payload.temperature if payload.temperature is not None else 0.2,
            enabled=payload.enabled if payload.enabled is not None else True,
            prompt_version="v1",
        )
        db.add(row)
    else:
        if payload.provider is not None:
            row.provider = payload.provider
        if payload.model is not None:
            row.model = payload.model
        if payload.temperature is not None:
            row.temperature = payload.temperature
        if payload.enabled is not None:
            row.enabled = payload.enabled

    write_audit(
        db,
        actor=current_user,
        action="agents.config_updated",
        details={"agent": name, "provider": row.provider, "model": row.model, "enabled": row.enabled},
    )
    db.commit()
    return AgentConfigOut(
        agent_name=row.agent_name,
        provider=row.provider or def_prov,
        model=row.model or def_model,
        temperature=row.temperature,
        enabled=row.enabled,
        prompt_version=row.prompt_version,
    )


@router.get("/runs")
def list_agent_runs(
    limit: int = 40,
    _: str = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(AgentRun).order_by(desc(AgentRun.created_at)).limit(min(limit, 100))
    ).all()
    return [
        {
            "id": str(r.id),
            "run_id": str(r.run_id),
            "agent_name": r.agent_name,
            "model": r.model,
            "prompt_version": r.prompt_version,
            "output_json": r.output_json,
            "tokens_in": r.tokens_in,
            "tokens_out": r.tokens_out,
            "cost_inr": float(r.cost_inr or 0),
            "latency_ms": r.latency_ms,
            "status": r.status,
            "created_at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
